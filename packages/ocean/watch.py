"""Deterministic, exploratory profile screening. No provider calls."""
from collections import defaultdict
from statistics import median
from datetime import datetime, timezone
from hashlib import sha256
from typing import Literal
import re

from pydantic import Field, model_validator
from sqlalchemy import select
from db.watch import screens, rules, alerts
from packages.ocean.contracts import Contract, Polygon, REGIONS, VARIABLES, Variable
from packages.ocean.query import valid_location
from packages.ocean.science import distance_km,select_value

METHOD="seasonal-mad-v1"
WIDTH=25

def season(value, peers):
    """One contribution per profile, then one per year. Report sensitivity to year removal."""
    years=defaultdict(list)
    for p,v in peers:
        years[p["time"][:4]].append(v)
    annual={y:median(xs) for y,xs in sorted(years.items())}
    floats=sorted({p["wmo"] for p,_ in peers})
    out=dict(years=annual,floats=floats,n=len(peers),status="insufficient")
    if len(annual)<5 or len(floats)<3:
        return out
    values=list(annual.values())
    base=median(values)
    scale=1.4826*median(abs(x-base) for x in values)
    if scale<=1e-9:
        return out
    sensitivity=[median(values[:i]+values[i+1:]) for i in range(len(values))]
    score=(value-base)/scale
    out.update(status="high" if abs(score)>=5 else "review" if abs(score)>=3.5 else "within",
               score=score,delta=value-base,baseline=base,scale=scale,
               sensitivity=[min(sensitivity),max(sensitivity)])
    return out


def regions(p):
    return [name for name,(w,s,e,n) in REGIONS.items() if w<=p["lon"]<=e and s<=p["lat"]<=n]


class Rule(Contract):
    parameter: Variable
    region: str|None=None
    boundary: Polygon|None=None
    low: int=Field(ge=0,lt=12000,multiple_of=25)
    high: int=Field(gt=0,le=12000,multiple_of=25)
    metric: Literal["value","delta","score"]
    direction: Literal["above","below"]
    threshold: float=Field(ge=-20000,le=20000,allow_inf_nan=False)
    frequency: Literal["hourly","daily","weekly"]="daily"
    severity: Literal["info","review","high"]="review"
    channel: Literal["in-app","email","telegram"]="in-app"
    paused: bool=False

    @model_validator(mode="after")
    def check(self):
        if self.high<=self.low or self.parameter=="PRES":
            raise ValueError("Choose a nonempty measurement range")
        if (self.region is not None)==(self.boundary is not None) or (
                self.region is not None and self.region not in REGIONS):
            raise ValueError("Provide one named region or custom polygon")
        return self

    def matches(self,record,band):
        if self.paused or record["parameter"]!=self.parameter or not self.low<=band["low"]<self.high:
            return False
        if self.boundary:
            if not self.boundary.contains((record["lon"],record["lat"])):
                return False
        elif self.region not in record["regions"]:
            return False
        v=band.get(self.metric)
        return v is not None and (v>self.threshold if self.direction=="above" else v<self.threshold)


def parse_rule(message):
    q=" ".join(message.lower().strip().rstrip(".").split())
    m=re.fullmatch(r"(?:notify me whenever |alert me when )?(?:the )?(.+?) between (\d+) and (\d+) (?:m|metres|meters) in (?:the )?(.+?) (exceeds|falls below)(?: (?:its |the )?seasonal baseline by)? (\d+(?:\.\d+)?)\s*(.*)",q)
    if not m:
        raise ValueError("Use the example format or the structured form")
    name,lo,hi,area,sign,t,unit=m.groups()
    var=next((k for k,v in VARIABLES.items() if name in v["aliases"]),None)
    region=next((k for k in REGIONS if area==k.lower()),None)
    metric="delta" if "seasonal baseline" in q else "value"
    if unit in ("z","scaled deviations"):
        metric="score"
    elif var is None or unit!=VARIABLES[var]["unit"].lower():
        raise ValueError("Use the displayed parameter unit or scaled deviations")
    above=sign=="exceeds"
    return Rule(parameter=var,region=region,low=int(lo),high=int(hi),metric=metric,
                direction="above" if above else "below",
                threshold=float(t)*(-1 if not above and metric!="value" else 1))


def notify(con,rule_id,owner,rule,record,now):
    """Called by the single publication writer. Coalesce matching bands per profile."""
    hits=[b for b in record["bands"] if rule.matches(record,b)]
    if not hits:
        return
    uid=sha256(f"{rule_id}|{record['profile']}|{record['parameter']}".encode()).hexdigest()
    gap={"hourly":3600,"daily":86400,"weekly":604800}[rule.frequency]
    if con.scalar(select(alerts.c.id).where((alerts.c.id==uid)|
             ((alerts.c.rule==rule_id)&(alerts.c.created>now-gap))).limit(1)):
        return
    best=max(hits,key=lambda b:abs(b[rule.metric]-rule.threshold))
    con.execute(alerts.insert().values(id=uid,rule=rule_id,owner=owner,created=now,
        delivery="in-app" if rule.channel=="in-app" else "queued",
        data=dict(rule=rule.model_dump(mode="json"),event=dict(record,bands=[best]),matches=len(hits))))


def publish_watch(con,manifest,dataset,old):
    if manifest["fixture"]:
        return
    rev=manifest["revision"]
    when=datetime.fromisoformat(manifest["published"])
    first_seen={}
    previous=(old or {}).get("record_hashes",{})
    if old:
        first_seen=dict(con.execute(select(screens.c.profile,screens.c.received).where(
            screens.c.revision==old["revision"])).all())
    received=set(manifest.get("new_profiles",[]))
    monitoring=[(r.id,r.owner,Rule.model_validate(r.data)) for r in con.execute(select(rules))]
    history=defaultdict(list)
    for p in sorted(dataset,key=lambda p:p["time"]):
        if not valid_location(p):
            continue
        grouped=defaultdict(lambda:defaultdict(list))
        for o in p["observations"]:
            if o["variable"]=="PRES":
                continue
            row,_=select_value(p,o,"strict")
            if row and 0<=row["depth_m"]<12000:
                grouped[o["variable"]][int(row["depth_m"]//WIDTH)*WIDTH].append(row["value"])
        pid=p["id"]
        measured=datetime.fromisoformat(p["time"])
        age=(when-measured).total_seconds()
        state=("backfill" if not previous else "new" if pid not in previous else
               "corrected" if previous[pid]!=manifest["record_hashes"][pid] else "retained")
        for var,values in grouped.items():
            key=(var,p["time"][5:7])
            local=[(other,bins) for other,bins in history[key]
                   if other["time"][:4]<p["time"][:4] and
                   distance_km((p["lon"],p["lat"]),(other["lon"],other["lat"]))<=150]
            medians={lo:median(v) for lo,v in values.items()}
            bands=[]
            for lo,value in sorted(medians.items()):
                peers=[(other,bins[lo]) for other,bins in local if lo in bins]
                result=season(value,peers)
                if result["status"]!="insufficient":
                    result["contributors"]=[dict(profile=q["id"],wmo=q["wmo"],date=q["time"],
                                                source=q["source_file"],value=v) for q,v in peers]
                bands.append(dict(result,low=lo,high=lo+WIDTH,value=value,count=len(values[lo])))
            history[key].append((p,medians))
            record=dict(profile=pid,revision=rev,parameter=var,unit=VARIABLES[var]["unit"],
                wmo=p["wmo"],lat=p["lat"],lon=p["lon"],regions=regions(p),measured=p["time"],
                received=first_seen.get(pid,manifest.get("arrivals",{}).get(pid,manifest["published"])),arrival="new" if state=="backfill" and pid in received else state,
                recent=0<=age<=30*86400,source=p["source_file"],bands=bands,method=METHOD)
            con.execute(screens.insert().values(revision=rev,profile=pid,parameter=var,
                measured=p["time"],received=record["received"],data=record))
            if state=="new" and record["recent"]:
                for rid,owner,rule in monitoring:
                    notify(con,rid,owner,rule,record,when.timestamp())
