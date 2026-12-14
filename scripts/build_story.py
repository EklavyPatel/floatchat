"""Regenerate the portable demo from the verified 2019 measurements."""
from pathlib import Path
import json
import base64

from db import store
from packages.ocean.contracts import Filters, REGIONS
from packages.ocean.query import analyze, month_period, polygon

web=Path("apps/web")
assets=web/"assets"
db=store.engine()
dataset={}
for variable in ("TEMP","PSAL"):
    f=Filters(variable=variable,periods=[month_period(m) for m in ("2019-02","2019-07")],
              area=polygon(REGIONS["Arabian Sea"]),wmo="2902269",depth_max=500,bin_m=25)
    summary,_=analyze(db,f)
    months=summary["groups"]
    if any(m["profiles"]!=3 or [b["bin"] for b in m["bins"]]!=list(range(20)) for m in months):
        raise ValueError("Inspect the reference coverage before refreshing the story")
    dataset[variable]=dict(unit=summary["units"][0],count=summary["counts"]["rows"],
        medians=[[b["median"] for b in m["bins"]] for m in months],
        profiles=[[b["profile_count"] for b in m["bins"]] for m in months])
latest=max(summary["profiles"],key=lambda p:p["time"])
payload=dict(series=dataset,position=[latest["lon"],latest["lat"]],date=latest["time"][:10],
             wmo=latest["wmo"],sources=[s["path"] for s in summary["sources"]],revision=summary["snapshot"]["revision"])
(assets/"story-data.js").write_text("export const storyData="+json.dumps(payload,separators=(',',':'))+";\n")

# Bundle only public presentation assets. Opening the saved file needs no server.
source=(web/"index.html").read_text()
dialog=source[source.index('<dialog id="story"'):source.index('</dialog>')+9]
css=(assets/"story.css").read_text()
script="\n".join((assets/f).read_text() for f in ("globe.js","story-data.js","story.js"))
script="\n".join(line.removeprefix("export ") for line in script.splitlines() if not line.startswith("import "))
doc=('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
     '<title>FloatChat · Saved ocean story</title><style>body{margin:0;background:#030d19}'+css+'</style><body>'+
     dialog+'<script>'+script+'</script></body></html>')
data=base64.b64encode((assets/"earth-blue-marble.jpg").read_bytes()).decode()
(Path("docs/hackathon")/"ocean-story.html").write_text(doc.replace("/assets/earth-blue-marble.jpg","data:image/jpeg;base64,"+data))
