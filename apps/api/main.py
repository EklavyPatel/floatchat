from collections import OrderedDict, deque
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
import asyncio
import json
import logging
import os
from pathlib import Path
import secrets
from threading import RLock
from time import monotonic, perf_counter, time
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import OperationalError

from apps.api import gemini
from apps.api.conversation import unsafe_request, REQUEST_SCOPE, Chat, apply, limited_plan, provider_plan, validate_plan
from db.store import SnapshotMissing, analyses as analysis_table, engine
from packages.ocean.contracts import BGC, Contract, Filters, METHOD, Position, REGIONS, Variable, WMO
from packages.ocean.exports import export, methods
from packages.ocean.query import analyze, catalog, nearest, polygon, profile, track
from services.mcp.client import call
from services.mcp.retrieval import retrieve


WEB=Path(__file__).resolve().parents[1]/"web"
LOGGER=logging.getLogger("floatchat")
COOKIE="floatchat_session"


class Recipe(Contract):
    snapshot: str
    filters: Filters
    method: Literal["floatchat-1"]


class SavedAnalyses:
    """One-worker result cache. Matched rows stay private to the signed-in browser session."""
    def __init__(self,session_db=None):
        self.session_db=session_db
        self.cache=OrderedDict()
        self.owners=OrderedDict()
        self.rates={}
        self.lock=RLock()

    def rate(self,owner):
        with self.lock:
            t=monotonic()
            self.rates={key:values for key,values in self.rates.items() if values[-1]>t-60}
            if len(self.rates)>=1500 and owner not in self.rates:
                raise HTTPException(429,"The analysis queue is busy. Retry in a minute.")
            entries=self.rates.setdefault(owner,deque())
            while entries and entries[0]<t-60:
                entries.popleft()
            if len(entries)>=25:
                raise HTTPException(429,"Wait a minute before running more analyses.")
            entries.append(t)

    def save(self,owner,summary,rows):
        uid=secrets.token_urlsafe(18)
        key=Filters.model_validate(summary["filters"]).model_dump_json()
        expires=time()+3600
        if self.session_db is not None:
            with self.session_db.begin() as con:
                con.execute(delete(analysis_table).where(analysis_table.c.expires<time()))
                con.execute(insert(analysis_table),dict(id=uid,owner=owner,revision=summary["snapshot"]["revision"],
                            filters=summary["filters"],expires=expires,method=summary["method"],
                            summary={k:summary[k] for k in ("counts","warnings","groups","sources")}))
        with self.lock:
            self.cache[key]=(summary,rows)
            self.cache.move_to_end(key)
            self.owners[uid]=(owner,key,expires)
            while len(self.cache)>25 or sum(len(r) for _,r in self.cache.values())>320_000:
                self.cache.popitem(last=False)
            while len(self.owners)>2000:
                self.owners.popitem(last=False)
        return dict(summary,id=uid)

    def get(self,owner,uid,db):
        with self.lock:
            entry=self.owners.get(uid)
            if entry and entry[0]==owner and entry[2]>=time():
                key=entry[1]
            else:
                key=None
            if key and key in self.cache:
                self.cache.move_to_end(key)
                summary,rows=self.cache[key]
                return dict(summary,id=uid),rows
        if key is None and self.session_db is not None:
            with self.session_db.connect() as con:
                filters=con.scalar(select(analysis_table.c.filters).where(
                    analysis_table.c.id==uid,analysis_table.c.owner==owner,analysis_table.c.expires>=time()))
            if filters is not None:
                key=Filters.model_validate(filters).model_dump_json()
        if key is None:
            raise HTTPException(404,"This analysis is unavailable in your session. Rerun the filters.")
        summary,rows=analyze(db,Filters.model_validate_json(key))
        return dict(summary,id=uid),rows

    def clear(self,owner):
        if self.session_db is not None:
            with self.session_db.begin() as con:
                con.execute(delete(analysis_table).where(analysis_table.c.owner==owner))
        with self.lock:
            self.owners=OrderedDict((uid,data) for uid,data in self.owners.items() if data[0]!=owner)


def create_app(db=None, planner=None):
    db=db or engine()
    session_url=os.getenv("ANALYSIS_DATABASE_URL")
    session_db=engine(url=session_url) if session_url else db if db.dialect.name=="sqlite" else None
    analyses=SavedAnalyses(session_db)
    # Access is checked against the live session before lookup, including on export.
    research_notes=OrderedDict()

    @asynccontextmanager
    async def lifespan(app):
        yield

    app=FastAPI(title="FloatChat",version="1.0.0",lifespan=lifespan,docs_url=None,redoc_url=None)
    from apps.api.accounts import configuration
    auth_url=configuration().get("url","")
    app.mount("/assets",StaticFiles(directory=WEB/"assets"),name="assets")

    @app.middleware("http")
    async def request_state(request, next_call):
        started=perf_counter()
        request.state.request_id=secrets.token_hex(8)
        cookie=request.cookies.get(COOKIE)
        if not cookie or len(cookie)!=43 or not all(c.isalnum() or c in "-_" for c in cookie):
            cookie=secrets.token_urlsafe(32)
        is_new=cookie!=request.cookies.get(COOKIE)
        request.state.owner=cookie
        allowed=os.getenv("APP_ORIGIN")
        origin=request.headers.get("origin")
        same_origin=(origin==allowed if allowed else origin==str(request.base_url).rstrip("/"))
        if request.method in {"POST","DELETE"} and origin and not same_origin:
            return JSONResponse({"code":"origin","message":"Use the configured application origin.",
                                 "request_id":request.state.request_id},403)
        if request.method in {"POST","DELETE"}:
            try:
                size=int(request.headers.get("content-length",0))
            except ValueError:
                return JSONResponse({"code":"body_size","message":"Invalid content length."},400)
            if not 0<=size<=150_000:
                return JSONResponse({"code":"body_size","message":"Request exceeds 150 KB."},413)
            # Enforce the same bound on streamed requests without Content-Length.
            body=bytearray()
            async for chunk in request.stream():
                if len(body)+len(chunk)>150_000:
                    return JSONResponse({"code":"body_size","message":"Request exceeds 150 KB."},413)
                body.extend(chunk)
            request._body=bytes(body)
        response=await next_call(request)
        if response.status_code>=429:
            LOGGER.warning(json.dumps(dict(event="request_failure",request_id=request.state.request_id,
                route=getattr(request.scope.get("route"),"path","unknown"),code=response.status_code,
                elapsed_ms=round(1000*(perf_counter()-started),1))))
        response.headers["X-Request-ID"]=request.state.request_id
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"]=f"default-src 'self'; connect-src 'self' {auth_url}; object-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"]="no-store"
        elif request.url.path=="/" or request.url.path.endswith((".js",".css")):
            response.headers["Cache-Control"]="no-cache"
        if is_new:
            response.set_cookie(COOKIE,cookie,httponly=True,samesite="strict",max_age=3600,
                                secure=os.getenv("SECURE_COOKIE")=="1")
        return response

    def error(request,status,code,message,fields=None):
        return JSONResponse({"code":code,"message":message,"request_id":request.state.request_id,
                             "fields":fields},status_code=status)

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ValidationError)
    async def validation(request,exc):
        fields=[{"field":".".join(map(str,e["loc"])),"message":e["msg"]} for e in exc.errors()]
        return error(request,422,"invalid_input",fields[0]["message"],fields)

    @app.exception_handler(SnapshotMissing)
    async def missing_snapshot(request,exc):
        return error(request,404,"snapshot_unavailable",str(exc))

    @app.exception_handler(OperationalError)
    async def database_error(request,exc):
        return error(request,503,"database_unavailable","The observation database is unavailable. Check migrations and connectivity.")

    @app.exception_handler(ValueError)
    async def bad_filter(request,exc):
        return error(request,422,"analysis_failed",str(exc))

    @app.exception_handler(KeyError)
    async def missing(request,exc):
        return error(request,404,"unavailable",str(exc.args[0]))

    @app.exception_handler(HTTPException)
    async def http_error(request,exc):
        return error(request,exc.status_code,"request_failed",str(exc.detail))

    @app.get("/",include_in_schema=False)
    def home():
        return FileResponse(WEB/"index.html")

    @app.get("/docs",include_in_schema=False)
    def documentation():
        return FileResponse(WEB/"api.html")

    @app.get("/health/live")
    def live():
        return {"status":"ok"}

    @app.get("/health/ready")
    def ready():
        try:
            data=catalog(db)
        except (SnapshotMissing,OperationalError):
            return JSONResponse({"status":"waiting for migrated, verified snapshot"},503)
        return {"status":"ready","snapshot":data["snapshot"]["revision"],
                "provider":gemini.provider()+" configured" if gemini.provider()!="limited" else "limited mode",
                "retrieval":"configured; checked per query" if os.getenv("VECTOR_ENABLED")=="1" else "local definitions"}

    @app.get("/api/v1/catalog")
    def get_catalog():
        status = {}
        try:
            info = json.loads((Path(os.getenv("DATA_DIR","data"))/"sync-status.json").read_text())
            status = {k:info.get(k) for k in ("state","checked","last_success","started","since","revision")}
        except (OSError,ValueError,AttributeError):
            pass
        return dict(catalog(db),sync=status,provider=gemini.provider())

    def perform(owner,filters):
        # Share deterministic computation only. Every caller gets a fresh private analysis ID.
        if not filters.snapshot:
            with db.connect() as con:
                from db.store import snapshot
                filters=filters.model_copy(update={"snapshot":snapshot(con)["revision"]})
        key=filters.model_dump_json()
        with analyses.lock:
            cached=analyses.cache.get(key)
        summary,rows=cached or analyze(db,filters)
        return analyses.save(owner,summary,rows)

    @app.get("/api/v1/positions")
    def positions(snapshot: str | None = None):
        from db.store import records, snapshot as load_snapshot
        from packages.ocean.query import compact_profile, valid_location
        with db.connect() as con:
            m = load_snapshot(con, snapshot)
            points = [compact_profile(p) for p in records(con, m["revision"]) if valid_location(p)]
        return {"positions": points[:4000], "total": len(points), "snapshot": m["revision"]}

    @app.post("/api/v1/search")
    def search(request:Request,filters:Filters):
        analyses.rate(request.state.owner)
        return perform(request.state.owner,filters)

    @app.post("/api/v1/recipes")
    def recipe(request:Request,recipe:Recipe):
        analyses.rate(request.state.owner)
        if recipe.filters.snapshot not in {None,recipe.snapshot}:
            raise ValueError("Recipe contains conflicting dataset revisions.")
        return perform(request.state.owner,recipe.filters.model_copy(update={"snapshot":recipe.snapshot}))

    @app.delete("/api/v1/session",status_code=204)
    def clear(request:Request):
        analyses.clear(request.state.owner)
        return Response(status_code=204)

    @app.get("/api/v1/find")
    @app.get("/api/v1/bgc")
    def lookup_profiles(request:Request,snapshot:str|None=None,qc:Literal["strict","delayed"]="strict",
                        parameter:Variable|None=None,offset:int=Query(0,ge=0),q:str=Query("",max_length=120)):
        from packages.ocean.availability import find_profiles
        return find_profiles(db,snapshot,qc,parameter,offset,q,bgc_only=request.url.path.endswith("/bgc"))

    @app.get("/api/v1/profiles/{profile_id}")
    def get_profile(profile_id:str,variable:Variable|None=None,qc:Literal["strict","delayed"]="strict",snapshot:str|None=None):
        if len(profile_id)!=24:
            raise HTTPException(404,"Profile identifier is unavailable.")
        return profile(db,profile_id,variable,qc,snapshot)

    @app.get("/api/v1/floats/{wmo}/track")
    def get_track(wmo:WMO,snapshot:str|None=None):
        return track(db,wmo,snapshot)

    @app.get("/api/v1/nearest")
    def get_nearest(lon:float=Query(ge=-180,le=180),lat:float=Query(ge=-90,le=90),
                    cutoff:date|None=None,snapshot:str|None=None,limit:int=Query(5,ge=1,le=20)):
        return nearest(db,(lon,lat),cutoff or datetime.now(timezone.utc).date(),snapshot,limit)

    @app.get("/api/v1/analyses/{uid}")
    def get_analysis(request:Request,uid:str):
        return analyses.get(request.state.owner,uid,db)[0]

    def subset(rows,profile_id,bin,group,utc_day):
        return [r for r in rows if (utc_day is None or r["time"][:10]==utc_day.isoformat())
                and (profile_id is None or r["profile_id"]==profile_id)
                and (bin is None or r["bin"]==bin) and (group is None or group in r["groups"])]

    @app.get("/api/v1/analyses/{uid}/rows")
    def get_rows(request:Request,uid:str,utc_day:date|None=None,offset:int=Query(0,ge=0),limit:int=Query(25,ge=1,le=250),
                 profile_id:str|None=None,bin:int|None=Query(None,ge=0,le=499),group:int|None=Query(None,ge=0,le=1),
                 sort:Literal["depth_m","wmo","time","value","pressure_dbar"]="time",descending:bool=False):
        summary,rows=analyses.get(request.state.owner,uid,db)
        selected=sorted(subset(rows,profile_id,bin,group,utc_day),key=lambda row:row[sort],reverse=descending)
        return dict(rows=selected[offset:offset+limit],total=len(selected),offset=offset,limit=limit,
                    snapshot=summary["snapshot"]["revision"])

    @app.get("/api/v1/analyses/{uid}/evidence")
    def evidence(request:Request,uid:str,utc_day:date|None=None,bin:int|None=Query(None,ge=0,le=499),group:int|None=Query(None,ge=0,le=1),
                 offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=100)):
        summary,rows=analyses.get(request.state.owner,uid,db)
        selected=subset(rows,None,bin,group,utc_day)
        contributors={}
        for row in selected:
            pid=row["profile_id"]
            if pid not in contributors:
                keys=("profile_id","wmo","time","source_file","source_url","source_index","lon","lat","cycle","mode")
                contributors[pid]=dict({k:row[k] for k in keys},count=0)
            contributors[pid]["count"]+=1
        return dict(profiles=list(contributors.values())[offset:offset+limit],total=len(contributors),
                    count_rows=len(selected),count_floats=len({r["wmo"] for r in selected}),bin=bin,group=group,
                    snapshot=summary["snapshot"]["revision"])

    @app.get("/api/v1/analyses/{uid}/time")
    def time_section(request:Request,uid:str):
        from collections import defaultdict
        from statistics import median
        summary,rows=analyses.get(request.state.owner,uid,db)
        bins=defaultdict(lambda:defaultdict(list))
        for row in rows:
            bins[(row["time"][:10],row["bin"],row["unit"])][row["profile_id"]].append(row["value"])
        if len(bins)>12000:
            raise ValueError("Reduce the date range or increase the depth bin for this view.")
        return {"cells":[dict(date=day,bin=b,unit=u,value=median([median(v) for v in ps.values()]),
                              profiles=len(ps)) for (day,b,u),ps in sorted(bins.items())]}

    @app.get("/api/v1/analyses/{uid}/briefing")
    def scientific_briefing(request:Request,uid:str):
        from apps.api.briefing import briefing
        summary,rows=analyses.get(request.state.owner,uid,db)
        return briefing(db,summary,rows)

    @app.post("/api/v1/analyses/{uid}/insight")
    async def insight(request:Request,uid:str):
        from apps.api.briefing import research_note
        owner=request.state.owner
        analyses.rate(owner)
        summary,rows=await run_in_threadpool(analyses.get,owner,uid,db)
        if not rows or len(summary["units"])!=1:
            raise ValueError("Choose one unit and at least one accepted reading.")
        cached=research_notes.get(uid)
        if cached:
            return cached
        if gemini.provider()!="Gemini":
            raise HTTPException(503,"Gemini is unavailable. The calculated report is still available.")
        note=await research_note(summary)
        if note["provider"]=="Gemini":
            research_notes[uid]=note
            if len(research_notes)>200:
                research_notes.popitem(last=False)
        return note

    @app.get("/api/v1/analyses/{uid}/export")
    def download(request:Request,uid:str,utc_day:date|None=None,format:Literal["csv","tsv","netcdf","summary","recipe","png","pdf"]="csv",
                 profile_id:str|None=None,bin:int|None=Query(None,ge=0,le=499),group:int|None=Query(None,ge=0,le=1)):
        summary,rows=analyses.get(request.state.owner,uid,db)
        rows=subset(rows,profile_id,bin,group,utc_day)
        if format=="pdf":
            if any(x is not None for x in (profile_id,bin,group,utc_day)):
                raise HTTPException(422,"Reports cover the full analysis.")
            from apps.api.briefing import briefing,report
            analyses.rate(request.state.owner)
            content=report(summary,briefing(db,summary,rows),research_notes.get(uid))
            mime,name="application/pdf","floatchat-research.pdf"
        elif format=="png":
            from packages.ocean.chart_png import plot_png
            content,mime,name=plot_png(summary),"image/png","floatchat-profile.png"
        else:
            scope={"profile_id":profile_id,"bin":bin,"group":group} if any(v is not None for v in (profile_id,bin,group)) else None
            if utc_day is not None:
                scope={**(scope or {}),"utc_day":utc_day.isoformat()}
            content,mime,name=export(summary,rows,format,scope)
        return Response(content,media_type=mime,headers={"Content-Disposition":f'attachment; filename="{name}"'})

    @app.get("/api/v1/analyses/{uid}/methods")
    def get_methods(request:Request,uid:str):
        summary,_=analyses.get(request.state.owner,uid,db)
        return methods(summary)

    @app.post("/api/v1/chat")
    async def chat(request:Request,chat:Chat):
        owner=request.state.owner
        analyses.rate(owner)
        started=perf_counter()
        description=await run_in_threadpool(catalog,db)
        default=Filters.model_validate(description["default"])
        current=chat.context
        previous=None
        if unsafe_request(chat.message):
            return dict(status="unsupported",provider="local",message=REQUEST_SCOPE,sources=[])
        if chat.analysis_id:
            previous,_=await run_in_threadpool(analyses.get,owner,chat.analysis_id,db)
            current=current or Filters.model_validate(previous["filters"])
        if current and current.snapshot and current.snapshot!=default.snapshot and chat.analysis_id is None:
            raise SnapshotMissing("Open a verified analysis before using a previous revision in chat.")
        revision=(current.snapshot if current else None) or default.snapshot
        today=datetime.now(timezone.utc).date()
        docs,retrieval_mode=await run_in_threadpool(retrieve,chat.message,revision)
        provider="limited"
        transport="local fallback"
        if previous and chat.message.strip().lower().startswith(("explain this chart","why ","what changed","interpret this","explain these results")):
            from apps.api.visual import explain
            details,provider=await explain(previous,chat.message)
            return dict(status="explain",message=details,provider=provider,
                        sources=[dict(title="Argo observations · "+revision,url=previous["doi"]),*docs])
        if planner or gemini.provider()!="limited":
            try:
                raw_plan=await asyncio.wait_for((planner or provider_plan)(chat.message,current,description,docs,today),15)
                plan=validate_plan(raw_plan)
                provider="test model" if planner else gemini.provider()
                if provider=="Gemini":
                    if plan.action not in ("clarify","unsupported","explain"):
                        apply(plan,current,default)
            except Exception as exc:
                LOGGER.warning("planning_fallback request=%s error=%s",request.state.request_id,type(exc).__name__)
                plan=limited_plan(chat.message,current,today)
                provider="limited · "+(str(exc) if isinstance(exc,gemini.Unavailable) else "model unavailable")
        else:
            plan=limited_plan(chat.message,current,today)
        base=dict(provider=provider,sources=docs,retrieval=retrieval_mode,fixture=description["snapshot"]["fixture"])
        if plan.action in {"clarify","unsupported","explain"}:
            message=plan.question or (REQUEST_SCOPE if plan.action=="unsupported" else "Which dates, area and variable should I use?" if plan.action=="clarify" else docs[0]["text"])
            years=[]
            if plan.action=="clarify" and "year" in message.lower():
                span=description["snapshot"]["dates"]
                years=sorted({span[0][:4],span[1][:4],*(month[:4] for month in description["snapshot"]["arabian_months"])},
                             reverse=True)[:4]
            return dict(base,status=plan.action,message=message,options=years)
        if plan.action=="nearest_floats":
            point=chat.point or (current.point if current else None)
            if point is None:
                return dict(base,status="clarify",message="Which point should I use? Choose Nearest floats on the map or enter longitude and latitude.",
                            options=["Choose a map point","Enter coordinates"])
            args=dict(point=point,cutoff=str(today),snapshot=revision)
            try:
                _,[result]=await call(("nearest_floats",args))
                transport="MCP"
            except Exception as exc:
                LOGGER.warning("nearest_fallback error=%s",type(exc).__name__)
                result=await run_in_threadpool(nearest,db,point,today,revision)
            return dict(base,status="nearest",nearest=result,message=result["label"],transport=transport)
        if chat.keep_region:
            plan=plan.model_copy(update={"region":None})
        if plan.region and not chat.confirm_region:
            proposed=polygon(REGIONS[plan.region])
            different=current and current.area and current.area.model_dump(mode="json")!=proposed
            if different or plan.region=="Equatorial Indian Ocean":
                w,s,e,n=REGIONS[plan.region]
                def coord(x,letters):
                    return f"{abs(x):g}°{letters[int(x>=0)]}"
                return dict(base,status="clarify",message=f"Use {plan.region} ({coord(s,'SN')} to {coord(n,'SN')}, {coord(w,'WE')} to {coord(e,'WE')})?",confirm_region=True,proposed_area=proposed,
                            options=["Apply proposed area","Keep current area"])
        filters=apply(plan,current,default)
        results=[]
        for f in filters:
            tool={"compare_periods":"compare_profiles","compare_areas":"compare_profiles","depth_time":"depth_time"}.get(plan.action,"find_profiles")
            try:
                _,[computed]=await call((tool,{"filters":f.model_dump(mode="json")}))
                f=Filters.model_validate(computed["filters"])
                transport="MCP"
            except Exception as exc:
                LOGGER.warning("mcp_fallback request=%s error=%s",request.state.request_id,type(exc).__name__)
            result=await run_in_threadpool(perform,owner,f)
            results.append(result)
            LOGGER.info("analysis request=%s id=%s transport=%s tool=%s docs=%s duration_ms=%.0f",
                        request.state.request_id,result["id"],transport,tool,[d["id"] for d in docs],
                        (perf_counter()-started)*1000)
        parts=[]
        for result in results:
            name=description["variables"][result["filters"]["variable"]]["name"]
            c=result["counts"]
            part=f"{name} · {c['profiles']} profiles · {c['rows']} accepted readings."
            if not c["rows"]:
                span=description["snapshot"]["dates"]
                part+=f" The snapshot spans {span[0][:10]} to {span[1][:10]}."
                if result["filters"]["variable"] in BGC:
                    part+=" This variable requires adjusted values, accepted QC and declared units."
            parts.append(part)
        if results[0]["counts"]["rows"] and len(results[0]["units"])==1:
            from apps.api.briefing import finding
            parts.append(finding(results[0]))
        return dict(base,status="complete" if any(r["counts"]["rows"] for r in results) else "no_data",
                    message=" ".join(parts),analysis=results[0],alternatives=results[1:],transport=transport)

    from apps.api import monitor
    from apps.api import release
    release.register(app,db,analyses)
    monitor.register(app,db,session_db or db,analyses)
    from apps.api import projects, investigate
    projects.register(app,db,session_db or db,analyses)
    investigate.register(app,db,analyses,perform)
    return app


app=create_app()
