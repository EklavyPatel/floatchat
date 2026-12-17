from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from math import ceil
from statistics import median, quantiles

from db import store
from .contracts import DOI, METHOD, REGIONS, VARIABLES, BGC, Filters, rectangle
from .science import DEPTH_ENGINE, distance_km, select_value

MAX_ROWS = 160_000
MAX_POINTS = 4000


def month_period(month):
    start = date.fromisoformat(f"{month}-01")
    end = start.replace(year=start.year+1,month=1) if start.month==12 else start.replace(month=start.month+1)
    return {"start":start.isoformat(),"end_exclusive":end.isoformat(),"label":start.strftime("%B %Y")}


def polygon(bounds):
    return dict(type="Polygon",coordinates=[[list(pair) for pair in rectangle(*bounds)]])


def public_manifest(manifest):
    return {k:v for k,v in manifest.items() if k not in {"record_hashes","verification","sources","arrivals","new_profiles"}}


def catalog(db):
    with db.connect() as con:
        m = store.snapshot(con)
    start,end = (date.fromisoformat(t[:10]) for t in m["dates"])
    months = m["arabian_months"]
    if not months:
        periods = [dict(start=str(start),end_exclusive=str(end+timedelta(days=1)))]
        area = None
    else:
        first,last = months[0],months[-1]
        if len(months)>=2 and start.year!=end.year:
            same_year = [m for m in months if m[:4]==first[:4] and m!=first]
            if same_year:
                target = int(first[5:]) + 5
                last = min(same_year, key=lambda m: (abs(int(m[5:])-target), m))
        # Keep the paired demo casts stable when older baseline files arrive.
        if {"2019-02", "2019-07"}.issubset(months):
            first, last = "2019-02", "2019-07"
        periods = [month_period(first),month_period(last)] if first!=last else [month_period(first)]
        area = polygon(REGIONS["Arabian Sea"])
    default = dict(variable="TEMP",periods=periods,area=area,snapshot=m["revision"],
                   view="compare" if len(periods)>1 else "profile")
    prompt = (f"Compare temperature in the Arabian Sea in {periods[0]['label']} and {periods[1]['label']} to 500 m"
              if len(periods)>1 else "Show temperature profiles in the loaded snapshot")
    prompts = [prompt, "Now show salinity for the same area", "Show temperature depth over time"]
    if m["fixture"]:
        prompts[0] = "Compare January and July 2023 temperature in the Arabian Sea to 500 m"
    return dict(snapshot=public_manifest(m),variables={k:dict(v,available=m["variables"].get(k,0))
                for k,v in VARIABLES.items()},regions=REGIONS,default=default,prompts=prompts, doi=DOI)


def valid_location(p):
    return p["position_qc"]=="1" and p["time_qc"]=="1"


def evidence_bin(depth, filters):
    return min(ceil((filters.depth_max-filters.depth_min)/filters.bin_m)-1,
               int((depth-filters.depth_min)//filters.bin_m))


def compact_profile(p):
    return {k:v for k,v in p.items() if k not in {"observations","family","ordinal"}}


def candidate_bounds(filters):
    regions = [p.area or filters.area for p in filters.periods]
    if any(region is None for region in regions):
        return None
    points = [point for region in regions for point in region.coordinates[0]]
    return min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)


def analyze(db, filters: Filters):
    with db.connect() as con:
        m = store.snapshot(con,filters.snapshot)
        revision = m["revision"]
        filters = filters.model_copy(update={"snapshot":revision})
        earliest = min(p.start for p in filters.periods)
        latest = max(p.end_exclusive for p in filters.periods)
        candidates = store.records(con,revision,start=str(earliest),end=str(latest),wmo=filters.wmo,
                                   ids=filters.profile_ids,bounds=candidate_bounds(filters))
        if not filters.profile_ids and len(candidates)>MAX_POINTS:
            raise ValueError("Too many profiles. Refine the geometry or UTC date range.")
        matched, excluded, members = {}, Counter(), {}
        for p in candidates:
            position = (p["lon"],p["lat"])
            groups = [i for i,interval in enumerate(filters.periods)
                      if str(interval.start)<=p["time"]<str(interval.end_exclusive)
                      and ((area:=interval.area or filters.area) is None or area.contains(position))]
            if not groups or (filters.point and distance_km(position,filters.point)>filters.radius_km):
                continue
            if not valid_location(p):
                excluded["position or time QC (profiles)"]+=1
                continue
            matched[p["id"]] = compact_profile(p)
            members[p["id"]] = groups
        rows = []
        present_ids = set()
        for pid,o in store.readings(con,revision,list(matched),filters.variable):
            present_ids.add(pid)
            p = matched[pid]
            row,reason = select_value(p,o,filters.qc)
            if reason:
                excluded[reason]+=1
                continue
            if not filters.depth_min<=row["depth_m"]<=filters.depth_max:
                excluded["outside depth interval"]+=1
                continue
            if len(rows)>=MAX_ROWS:
                raise ValueError("Too many measurements. Refine the date or depth interval.")
            rows.append({**p,**row,"profile_id":pid,"groups":members[pid],
                         "bin":evidence_bin(row["depth_m"],filters),"snapshot":revision,"fixture":m["fixture"]})
    excluded["variable absent (profiles)"] += len(matched)-len(present_ids)
    by_group = defaultdict(list)
    map_profiles = {}
    units = sorted({row["unit"] for row in rows})
    for row in rows:
        pid=row["profile_id"]
        map_profiles[pid] = dict(matched[pid],groups=members[pid])
        for group in row["groups"]:
            by_group[group].append(row)
    bins = [aggregate(by_group[i],filters) for i in range(len(filters.periods))]
    warnings = []
    if not rows:
        warnings.append("No qualifying observations match the exact area, UTC dates, depth and QC settings.")
        if filters.variable in BGC:
            warnings.append("BGC requires adjusted measurements, accepted QC and declared units.")
    elif len(units)>1:
        warnings.append("The source units differ. Use the table or select a smaller set with compatible units.")
    if len(filters.periods)==2:
        for i, period in enumerate(filters.periods):
            sparse = sum(b["sparse"] for b in bins[i])
            missing = ceil((filters.depth_max-filters.depth_min)/filters.bin_m)-len(bins[i])
            if sparse or missing:
                warnings.append(f"{period.title} has {sparse} depth ranges with limited sampling and {missing} without readings.")
        floats_a,floats_b=({row["wmo"] for row in by_group[i]} for i in range(2))
        shared = len(floats_a & floats_b)
        warnings.append(f"{shared} {'float' if shared==1 else 'floats'} sampled both groups. Comparisons describe only the profiles shown.")
    differences=[]
    if len(bins)==2 and len(units)==1:
        lookup = {a["bin"]:a for a in bins[0] if not a["sparse"]}
        differences = [dict(bin=b["bin"], min=b["min"],max=b["max"],
                            value=b["median"]-lookup[b["bin"]]["median"])
                       for b in bins[1] if not b["sparse"] and b["bin"] in lookup]
    views = [] if not rows else ["profile","compare","time","table"] if len(units)==1 else ["table"]
    available = sorted({(r["source_file"],r["source_url"]) for r in rows})
    summary = dict(
        filters=filters.model_dump(mode="json"), snapshot=public_manifest(m), method=METHOD, depth_engine=DEPTH_ENGINE,
        counts=dict(rows=len(rows),profiles=len(map_profiles),floats=len({p["wmo"] for p in map_profiles.values()}),
                    examined_profiles=len(matched)),
        groups=[dict(label=p.title,profiles=len({r["profile_id"] for r in by_group[i]}),
                     floats=len({r["wmo"] for r in by_group[i]}),rows=len(by_group[i]),
                     units=sorted({r["unit"] for r in by_group[i]}),bins=bins[i])
                for i,p in enumerate(filters.periods)],
        profiles=list(map_profiles.values()),units=units,excluded=dict(excluded),views=views,
        warnings=warnings,difference=differences,sources=[next((source for source in m["sources"] if source["path"]==path),dict(path=path,url=url))
                  for path,url in available],doi=DOI,
    )
    return summary, rows


def aggregate(rows, filters):
    values=defaultdict(lambda:defaultdict(list))
    floats=defaultdict(set)
    units=defaultdict(set)
    for r in rows:
        b=r["bin"]
        values[b][r["profile_id"]].append(r["value"])
        floats[b].add(r["wmo"])
        units[b].add(r["unit"])
    bins=[]
    for b,ps in sorted(values.items()):
        medians=[median(v) for v in ps.values()]
        q1,_,q3=quantiles(medians,n=4,method="inclusive") if len(medians)>1 else medians*3
        lo=filters.depth_min+filters.bin_m*b
        compatible = len(units[b])==1
        bins.append(dict(bin=b,min=lo,max=min(filters.depth_max,lo+filters.bin_m),
            median=median(medians) if compatible else None,q1=q1 if compatible else None,q3=q3 if compatible else None,
            profile_count=len(ps),float_count=len(floats[b]),
            sparse=len(ps)<filters.sparse_profiles or len(floats[b])<filters.sparse_floats))
    return bins


def profile(db, uid, variable=None, qc="strict", revision=None):
    with db.connect() as con:
        m=store.snapshot(con,revision)
        if not (ps:=store.records(con,m["revision"],ids=[uid])):
            raise KeyError("Profile is unavailable in this snapshot.")
        p=compact_profile(ps[0])
        companions=[]
        if p["product"]=="core" and valid_location(p):
            for other in store.records(con,m["revision"],wmo=p["wmo"]):
                if (other["product"]=="synthetic" and other["cycle"]==p["cycle"]
                        and other["direction"]==p["direction"] and valid_location(other)):
                    codes=sorted({o["variable"] for _,o in store.readings(con,m["revision"],[other["id"]])
                                  if o["variable"] in BGC and select_value(other,o,qc)[0]})
                    if codes:
                        companions.append(dict(compact_profile(other),bgc_codes=codes))
        rows=[]
        excluded=Counter()
        for _,o in store.readings(con,m["revision"],[uid],variable):
            row,reason=select_value(p,o,qc) if valid_location(p) else (None,"position or time QC")
            if row:
                rows.append(dict(row,profile_id=uid))
            else:
                excluded[reason]+=1
    rows.sort(key=lambda r:(r["variable"],r["depth_m"]))
    return dict(profile=p,companions=companions,rows=rows,excluded=dict(excluded),snapshot=public_manifest(m),
                source=next((s for s in m["sources"] if s["path"]==p["source_file"]),None),
                variables=sorted({r["variable"] for r in rows}),
                sampling_range=[min(r["depth_m"] for r in rows),max(r["depth_m"] for r in rows)] if rows else [])


def track(db,wmo,revision=None):
    with db.connect() as con:
        m=store.snapshot(con,revision)
        ps=[p for p in store.records(con,m["revision"],wmo=wmo) if valid_location(p)]
    segments=[]
    for p in ps:
        if not segments or (datetime.fromisoformat(p["time"])-datetime.fromisoformat(segments[-1][-1]["time"])).days>45:
            segments.append([])
        segments[-1].append(compact_profile(p))
    return dict(segments=segments,last=ps[-1]["time"] if ps else None,wmo=wmo,
                label="Links between reported observations",snapshot=m["revision"])


def nearest(db,point,cutoff,revision=None,limit=5):
    with db.connect() as con:
        m=store.snapshot(con,revision)
        latest={}
        for p in store.records(con,m["revision"],end=str(cutoff)):
            if valid_location(p):
                latest[p["wmo"]]=p
    ranked=[dict(compact_profile(p),distance_km=distance_km(point,(p["lon"],p["lat"])),
                 age_days=(cutoff-date.fromisoformat(p["time"][:10])).days)
            for p in latest.values()]
    return dict(positions=sorted(ranked,key=lambda p:p["distance_km"])[:limit],point=point,
                cutoff=str(cutoff),label="Latest historical reported position per float before the UTC cutoff",
                snapshot=public_manifest(m))
