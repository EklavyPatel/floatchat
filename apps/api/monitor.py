"""Public scientific evidence, private browser-bound rules and notification history."""
from collections import defaultdict
from datetime import datetime,timezone,timedelta
from hashlib import sha256
import os
import re
import secrets
from statistics import median
from time import time
from typing import Literal

from fastapi import HTTPException,Request,Query
from pydantic import Field
from sqlalchemy import select,delete,update,func

from db.store import snapshot,profiles
from db.watch import screens,rules,alerts
from packages.ocean.watch import Rule,parse_rule
from packages.ocean.contracts import Contract,REGIONS,VARIABLES,Variable
from apps.api import gemini
from apps.api.accounts import uses_cloud, workspace

def actor(request):
    if "authorization" in request.headers:
        if uses_cloud(request):
            raise HTTPException(401,"Use account storage for signed-in requests.")
        from apps.api.accounts import verified_user
        return verified_user(request.headers["authorization"])
    key=request.headers.get("x-research-key","")
    if not re.fullmatch("[a-f0-9]{64}",key):
        raise HTTPException(401,"Use a private research key.")
    return sha256(key.encode()).hexdigest()

def location(data,region):
    return region is None or region in data["regions"]


class RuleText(Contract):
    message:str=Field(min_length=5,max_length=500)


class Choice(Contract):
    focus:Literal["coverage","spread","replication"]


def register(app,db,session,analyses):
    @app.get("/api/v1/watch")
    def dashboard(parameter:Variable="TEMP",region:str|None=None,low:int=Query(0,ge=0),
                  high:int=Query(500,le=12000),severity:Literal["flags","review","high","all"]="flags",
                  offset:int=Query(0,ge=0)):
        if low>=high or low%25 or high%25 or (region and region not in REGIONS):
            raise ValueError("Invalid watch window")
        current=datetime.now(timezone.utc)
        by_month=defaultdict(list)
        coverage=defaultdict(set)
        active=set()
        distribution=defaultdict(set)
        events=[]
        samples=assessed=flagged=0
        received=recent_count=new_flags=0
        with db.connect() as con:
            m=snapshot(con)
            rev=m["revision"]
            for pid,wmo,when,x,y in con.execute(select(profiles.c.id,profiles.c.wmo,profiles.c.time,
                    profiles.c.lon,profiles.c.lat).where(profiles.c.revision==rev)):
                for name,(w,s,e,n) in REGIONS.items():
                    if w<=x<=e and s<=y<=n:
                        coverage[name].add(pid)
                        distribution[name].add(wmo)
                if timedelta(0)<=current-datetime.fromisoformat(when)<=timedelta(days=30):
                    active.add(wmo)
            query=select(screens.c.data).where(screens.c.revision==rev,screens.c.parameter==parameter)
            for d in con.scalars(query.order_by(screens.c.measured.desc(),screens.c.profile)):
                if not location(d,region):
                    continue
                selected=[b for b in d["bands"] if low<=b["low"]<high]
                if not selected:
                    continue
                samples+=1
                by_month[d["measured"][:7]].append(median(b["value"] for b in selected))
                assessed+=sum(b["status"]!="insufficient" for b in selected)
                flags=[b for b in selected if b["status"] in ("review","high")]
                flagged+=len(flags)
                if d["arrival"]=="new":
                    received+=1
                    recent_count+=int(d["recent"])
                    new_flags+=len(flags)
                hits=selected if severity=="all" else flags if severity=="flags" else [
                    b for b in flags if b["status"]==severity]
                if hits:
                    best=max(hits,key=lambda b:abs(b.get("score",0)))
                    events.append(dict({k:v for k,v in d.items() if k!="bands"},band={k:v for k,v in
                        best.items() if k!="contributors"},matches=len(hits)))
        return dict(revision=rev,latest=m["dates"][-1],published=m["published"],active30=len(active),
            coverage={k:dict(profiles=len(coverage[k]),floats=len(distribution[k])) for k in REGIONS},
            newly_received=received,recent_arrivals=recent_count,new_flags=new_flags,
            parameter=parameter,profiles=samples,assessed=assessed,flagged=flagged,
            events=events[offset:offset+50],total=len(events),fixture=m["fixture"],
            monthly=[dict(month=k,n=len(v),value=median(v)) for k,v in sorted(by_month.items())])

    @app.get("/api/v1/watch/{pid}/{parameter}")
    def evidence(pid:str,parameter:Variable,revision:str):
        with db.connect() as con:
            row=con.scalar(select(screens.c.data).where(screens.c.revision==revision,
                                screens.c.profile==pid,screens.c.parameter==parameter))
        if not row:
            raise HTTPException(404,"This screened profile is unavailable.")
        with db.connect() as con:
            available=con.execute(select(screens.c.parameter,screens.c.data).where(
                screens.c.revision==revision,screens.c.profile==pid,screens.c.parameter!=parameter))
            related={key:[b["low"] for b in info["bands"]] for key,info in available}
            profile=con.scalar(select(profiles.c.record).where(profiles.c.revision==revision,profiles.c.id==pid))
        return dict(row,related=related,scheme=profile["scheme"],cycle=profile["cycle"])

    @app.post("/api/v1/watch/{pid}/{parameter}/explain")
    async def explain(request:Request,pid:str,parameter:Variable,revision:str,low:int):
        analyses.rate(request.state.owner)
        from fastapi.concurrency import run_in_threadpool
        d=await run_in_threadpool(evidence,pid,parameter,revision)
        b=next((b for b in d["bands"] if b["low"]==low),None)
        if not b or "score" not in b:
            return dict(provider="Python",text="Insufficient independent historical support or spread.")
        focus="coverage"
        provider="Python"
        if gemini.provider()=="Gemini":
            try:
                choice=await gemini.generate(Choice,"Pick an explanatory focus for this exploratory screen. No diagnosis.",
                    {k:b[k] for k in ("value","delta","score","scale","years")})
                focus=choice.focus
                provider="Gemini selected focus · verified Python results"
            except gemini.Unavailable:
                pass
        detail={"coverage":f"Matched {len(b['years'])} earlier years and {len(b['floats'])} floats.",
                "spread":f"Scaled median absolute deviation was {b['scale']:.4g} {d['unit']}.",
                "replication":"Check adjacent depths and independent floats before drawing conclusions."}
        return dict(provider=provider,text=f"Departure {b['delta']:+.4g} {d['unit']}. "+detail[focus]+
                    " This is a profile comparison. It cannot establish an event or cause.")

    @app.post("/api/v1/rules/parse")
    def parse(request:Request,body:RuleText):
        analyses.rate(request.state.owner)
        return parse_rule(body.message)

    @app.get("/api/v1/rules")
    def inbox(request:Request):
        if uses_cloud(request):
            return workspace(request,"rules")
        who=actor(request)
        with session.connect() as con:
            return dict(rules=[dict(id=r.id,**r.data) for r in con.execute(select(rules).where(rules.c.owner==who))],
                history=[dict(id=r.id,created=r.created,delivery=r.delivery,**r.data) for r in con.execute(
                    select(alerts).where(alerts.c.owner==who).order_by(alerts.c.created.desc()).limit(50))])

    @app.post("/api/v1/rules")
    def save(request:Request,body:Rule,id:str|None=None):
        analyses.rate(request.state.owner)
        if uses_cloud(request):
            if body.channel!="in-app":
                raise HTTPException(403,"Personal accounts support in-app notifications.")
            record=body.model_dump(mode="json")
            result=workspace(request,"save_rule",id=id,data=record)
            return dict(id=result["id"],**record)
        who=actor(request)
        if body.channel!="in-app" and who!=os.getenv("WATCH_OPERATOR_HASH"):
            raise HTTPException(403,"External delivery requires a verified operator route.")
        record=body.model_dump(mode="json")
        with session.begin() as con:
            if id:
                changed=con.execute(update(rules).where(rules.c.owner==who,rules.c.id==id).values(data=record))
                if not changed.rowcount:
                    raise HTTPException(404,"Rule unavailable.")
            else:
                if con.scalar(select(func.count()).select_from(rules).where(rules.c.owner==who))>=20:
                    raise HTTPException(429,"Twenty rules per identity.")
                id=secrets.token_hex(16)
                con.execute(rules.insert().values(id=id,owner=who,data=record,created=time()))
        return dict(id=id,**record)

    @app.delete("/api/v1/rules/{id}")
    def remove(request:Request,id:str):
        if uses_cloud(request):
            return workspace(request,"delete_rule",id=id)
        with session.begin() as con:
            changed=con.execute(delete(rules).where(rules.c.owner==actor(request),rules.c.id==id))
            if not changed.rowcount:
                raise HTTPException(404,"Rule unavailable.")
            con.execute(update(alerts).where(alerts.c.rule==id,alerts.c.delivery=="queued").values(delivery="cancelled"))
        return {"removed":True}
