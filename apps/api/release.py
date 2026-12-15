"""Public matched measurements and isolated, non-persistent CSV inspection."""
import csv
from io import StringIO
import json
import math
from pathlib import Path
from statistics import median

from fastapi import HTTPException, Request
from pydantic import Field

from db import store
from packages.ocean.contracts import BGC, Contract, VARIABLES
from packages.ocean.query import valid_location
from packages.ocean.science import distance_km, select_value


class Upload(Contract):
    csv_text: str = Field(min_length=1, max_length=135000)


def inspect_csv(text):
    # Only scalar long-format CSV. No archive extraction, formula execution, paths or storage.
    reader = csv.DictReader(StringIO(text.lstrip("\ufeff")), strict=True)
    try:
        keys = reader.fieldnames or []
        required = {"depth_m","variable","value","unit"}
        if len(keys)!=len(set(keys)) or len(keys)>40 or not required.issubset(keys):
            raise ValueError("Required columns are depth_m, variable, value and unit.")
        rows = []
        rejected = 0
        for i, row in enumerate(reader,2):
            if i>3001 or None in row or None in row.values():
                raise ValueError("Check column counts. Limit uploads to 3,000 rows.")
            code = row["variable"].strip().upper()
            if code not in VARIABLES or row["unit"].strip()!=VARIABLES[code]["unit"]:
                raise ValueError(f"Unsupported parameter or unit on row {i}. See the template.")
            if any(k in row and row[k]!="1" for k in ("qc","pressure_qc","position_qc","time_qc")):
                rejected+=1
                continue
            if code in BGC and (("mode" in row and row["mode"] not in ("A","D")) or
                               ("value_field" in row and row["value_field"]!="adjusted")):
                rejected+=1
                continue
            try:
                depth, value = float(row["depth_m"]),float(row["value"])
            except ValueError:
                raise ValueError(f"Invalid numeric fields on row {i}.") from None
            if not 0<=depth<=12000 or not math.isfinite(value) or abs(value)>1e8:
                raise ValueError(f"Check depth and value on row {i}.")
            rows.append((code,depth,value))
    except csv.Error:
        raise ValueError("Invalid CSV syntax.") from None
    if not rows:
        raise ValueError("No usable readings in this file.")
    groups=[]
    for code in sorted({r[0] for r in rows}):
        samples=sorted((d,v) for k,d,v in rows if k==code)
        groups.append(dict(code=code,unit=VARIABLES[code]["unit"],samples=samples,
                           median=median(v for _,v in samples)))
    return dict(groups=groups,accepted=len(rows),excluded=rejected,verified=False)


def pairs(db,revision,depth):
    reference=json.loads((Path(__file__).parents[1]/"web/assets/noaa.json").read_text())
    reference={k:v["sst"] for k,v in reference.items() if v.get("sst")}
    with db.connect() as con:
        m=store.snapshot(con,revision)
        if m["fixture"] or not reference:
            return []
        profiles={p["id"]:p for p in store.records(con,m["revision"],ids=list(reference)) if valid_location(p)}
        matched={}
        for pid,obs in store.readings(con,m["revision"],list(profiles),"TEMP"):
            p=profiles[pid]
            s=reference[pid]
            if p["time"][:10]!=s["date"]:
                continue
            row,_=select_value(p,obs,"strict")
            if not row:
                continue
            distance=distance_km((p["lon"],p["lat"]),(s["lon"],s["lat"]))
            gap=abs(row["depth_m"]-depth)
            if distance>25 or gap>max(10,depth*0.05) or (pid in matched and matched[pid]["gap"]<=gap):
                continue
            matched[pid]=dict(id=pid,wmo=p["wmo"],time=p["time"],file=p["source_file"],
                grid=s,distance_km=distance,argo=row["value"],depth=row["depth_m"],
                gap=gap,difference=row["value"]-s["value"])
    return sorted(matched.values(),key=lambda r:r["time"])


def register(app,db,analyses):
    from apps.api.accounts import configuration
    app.get("/api/v1/account")(configuration)

    @app.post("/api/v1/inspect-csv")
    def inspect(request:Request, body:Upload):
        analyses.rate(request.state.owner)
        return inspect_csv(body.csv_text)

    @app.get("/api/v1/surface-pairs")
    def compare(request:Request,depth:int=100,snapshot:str|None=None):
        if depth not in (0,25,50,100,200,500):
            raise HTTPException(422,"Unsupported comparison depth.")
        analyses.rate(request.state.owner)
        return {"pairs":pairs(db,snapshot,depth)}
