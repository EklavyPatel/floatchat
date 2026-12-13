"""Citable summaries and a conservative historical screen for a single depth band."""
from collections import defaultdict
from statistics import median
from io import BytesIO
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont

from db import store
from packages.ocean.contracts import VARIABLES, Filters
from packages.ocean.query import evidence_bin, valid_location
from packages.ocean.science import distance_km, select_value
from packages.ocean.chart_png import plot_png

CONTEXT = {
    "TEMP": "Sunlight warms the upper ocean. Wind mixing and currents can change the vertical temperature pattern.",
    "PSAL": "Rain and river inflow can dilute seawater. Evaporation can concentrate salt, and currents move water between regions.",
    "PRES": "Pressure generally rises with the weight of water above. Here depth is calculated from pressure and latitude.",
    "DOXY": "Ventilation, respiration and temperature can all affect dissolved oxygen.",
    "CHLA": "Chlorophyll is a pigment indicator. Light and nutrients can influence its distribution.",
}


def finding(summary):
    variable = summary["filters"]["variable"]
    groups = summary["groups"]
    if len(summary["units"]) != 1 or not all(g["bins"] for g in groups):
        return "Coverage or unit compatibility is insufficient for a comparison."
    unit = summary["units"][0]
    if len(groups) == 2:
        pairs = {b["bin"]: b for b in groups[1]["bins"]}
        a = next((b for b in groups[0]["bins"] if b["bin"] in pairs), None)
        if not a:
            return "The groups have no shared depth band."
        b = pairs[a["bin"]]
        return (f"At {a['min']:g}–{a['max']:g} m, median {VARIABLES[variable]['name'].lower()} was "
                f"{a['median']:.3f} {unit} in A and {b['median']:.3f} {unit} in B. "
                f"B minus A was {b['median']-a['median']:+.3f} {unit}. "
                f"The bands include {a['profile_count']} and {b['profile_count']} profiles respectively.")
    a,b = groups[0]["bins"][0], groups[0]["bins"][-1]
    line = f"The median at {a['min']:g}–{a['max']:g} m was {a['median']:.3f} {unit}."
    if a != b:
        line += f" At {b['min']:g}–{b['max']:g} m it was {b['median']:.3f} {unit}."
    return line


def screen(target, historical):
    # One vote per profile within each year and one vote per year across the baseline.
    years = defaultdict(list)
    floats = set()
    for year,wmo,values in historical:
        years[year].append(median(values))
        floats.add(wmo)
    annual = {y:median(vals) for y,vals in sorted(years.items())}
    output = dict(years=annual, floats=len(floats), target=target, status="insufficient")
    if len(annual)<5 or len(floats)<3:
        return output
    center = median(annual.values())
    mad = median(abs(v-center) for v in annual.values())
    if mad == 0:
        return output
    score = (target-center)/(1.4826*mad)
    return dict(output, baseline=center, delta=target-center, score=score,
                status="review" if abs(score)>=3.5 else "within")


def briefing(db, summary, rows):
    if not rows or len(summary["units"]) != 1:
        raise ValueError("Choose one unit and at least one accepted observation.")
    f = Filters.model_validate(summary["filters"])
    # Newest contributing profile, shallowest observed bin. Never mix depths or future years.
    focus = max(rows, key=lambda r:(r["time"],r["profile_id"],-r["bin"]))
    value = median(r["value"] for r in rows if r["profile_id"]==focus["profile_id"] and r["bin"]==focus["bin"])
    rev = summary["snapshot"]["revision"]
    with db.connect() as con:
        peers = {p["id"]:p for p in store.records(con,rev,end=focus["time"][:4])
                 if valid_location(p) and p["time"][5:7]==focus["time"][5:7] and
                 distance_km((p["lon"],p["lat"]),(focus["lon"],focus["lat"]))<=150}
        samples = defaultdict(list)
        for pid,o in store.readings(con,rev,list(peers),f.variable):
            row,_ = select_value(peers[pid],o,f.qc)
            if (row and row["unit"]==focus["unit"] and f.depth_min<=row["depth_m"]<=f.depth_max
                    and evidence_bin(row["depth_m"],f)==focus["bin"]):
                samples[pid].append(row["value"])
    history = screen(value,[(peers[k]["time"][:4],peers[k]["wmo"],v) for k,v in samples.items()])
    lo=f.depth_min + focus["bin"]*f.bin_m
    history.update(date=focus["time"][:10], wmo=focus["wmo"], low=lo, high=min(f.depth_max,lo+f.bin_m),
                   profile=focus["profile_id"], contributors=sorted(samples))
    return dict(finding=finding(summary),context=CONTEXT[f.variable],history=history,
                caution="Sampling is limited. These profiles cannot establish a cause or regional trend."
                if any(b["sparse"] for g in summary["groups"] for b in g["bins"])
                else "These observations alone cannot establish a cause or regional trend.")


def report(summary, brief):
    """Two print-ready A4 pages, with chart and reproducible source references."""
    pages=[]
    ink,teal,muted="#102944","#006960","#425a72"
    fonts={n:ImageFont.load_default(size=n) for n in (21,24,28,36,52)}
    def label(x,y,text,n=24,color=ink):
        draw.text((x,y),str(text).replace("–","-"),font=fonts[n],fill=color)
    def paragraph(y,text,limit=4):
        lines=wrap(text,78)[:limit]
        for line in lines:
            label(76,y,line)
            y+=34
        return y+18
    def page(title):
        nonlocal draw
        image=Image.new("RGB",(1240,1754),"white")
        pages.append(image)
        draw=ImageDraw.Draw(image)
        draw.rectangle((0,0,1240,202),fill=ink)
        label(76,44,"FloatChat    /    OCEAN RESEARCH                                      "+str(len(pages)).zfill(2),24,"#66ecd7")
        label(76,100,title,52,"white")
        label(76,1674,summary["snapshot"]["revision"]+"    /    "+summary["method"]+"    /    "+("SYNTHETIC FIXTURE" if summary["snapshot"]["fixture"] else summary["doi"]),21,muted)
    draw=None
    f=summary["filters"]
    page(VARIABLES[f["variable"]]["name"]+" by depth")
    c=summary["counts"]
    label(76,242,f"{c['rows']:,} readings     /     {c['profiles']} profiles     /     {c['floats']} float(s)",36,teal)
    y=306
    for i,p in enumerate(f["periods"]):
        label(76,y,f"{'AB'[i]}    {p['start']} to {p['end_exclusive']} (end excluded, UTC)     {f['depth_min']:g}–{f['depth_max']:g} m")
        y+=38
    pages[0].paste(Image.open(BytesIO(plot_png(summary))),(76,398))
    label(76,1120,"Observed pattern",28,teal)
    y=paragraph(1170,brief["finding"])
    label(76,y,"Interpretation and limits",28,teal)
    paragraph(y+50,brief["context"]+" "+brief["caution"],6)
    page("Methods and evidence")
    h=brief["history"]
    label(76,254,"Historical screen",36,teal)
    y=paragraph(320,f"WMO {h['wmo']} on {h['date']}, {h['low']:g}–{h['high']:g} m. Profile median {h['target']:.3f} {summary['units'][0]}. "
                f"Matched {len(h['years'])} earlier years and {h['floats']} floats within 150 km in the same calendar month.")
    status=("Too little independent coverage or spread to flag an anomaly." if h["status"]=="insufficient" else
            f"Baseline {h['baseline']:.3f}. Robust score {h['score']:+.2f}. "+("Review this observation." if h["status"]=="review" else "Below the review threshold."))
    y=paragraph(y,status)
    y=paragraph(y,"Screen uses yearly medians of profile medians, at least five years and three floats. Review when absolute deviation reaches 3.5 times the scaled median absolute deviation. This is an exploratory check.")
    label(76,y,"Sampling and quality",28,teal)
    y=paragraph(y+46,f"QC policy {f['qc']}. Each {f['bin_m']} m band gives each profile one vote. Open circles indicate sparse sampling. Depth method {summary['depth_engine']}.")
    ps=summary["profiles"]
    y=paragraph(y,f"Sample extent {min(p['lat'] for p in ps):.3f} to {max(p['lat'] for p in ps):.3f} degrees latitude, {min(p['lon'] for p in ps):.3f} to {max(p['lon'] for p in ps):.3f} degrees longitude.")
    label(76,y,f"Source files  /  {len(summary['sources'])}",28,teal)
    y+=48
    for s in summary["sources"][:16]:
        if y>1450:
            page("Source files continued")
            y=250
        label(76,y,s["path"],21)
        label(76,y+30,"SHA-256  "+s.get("sha256","unavailable"),21,muted)
        y+=74
    paragraph(y,"Showing up to 16 source files. For exact boundaries and individual readings export the analysis recipe and CSV with methods from FloatChat.")
    output=BytesIO()
    pages[0].save(output,format="PDF",resolution=150,save_all=True,append_images=pages[1:],quality=92)
    return output.getvalue()
