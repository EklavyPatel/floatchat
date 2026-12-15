"""Build a historical comparison, its recipe and an exact profile screen from the pilot DB."""
import json
from pathlib import Path

from sqlalchemy import select
from db import store
from db.watch import screens
from packages.ocean.query import analyze, catalog, Filters
from packages.ocean.exports import export
from apps.api.briefing import briefing,report


def main():
    db=store.engine()
    c=catalog(db)
    rev=c["snapshot"]["revision"]
    if rev!="argo-47685d35cabb":
        raise ValueError("Run the pilot in a fresh local database first.")
    f=Filters.model_validate(c["default"])
    a,rows=analyze(db,f)
    brief=briefing(db,a,rows)
    with db.connect() as con:
        event=con.scalar(select(screens.c.data).where(screens.c.revision==rev,
              screens.c.parameter=="TEMP",screens.c.profile=="4bd3aa2e852b558878d0e890"))
    band=next(b for b in event["bands"] if b["low"]==475)
    if band["status"]!="review" or len(band["years"])!=9:
        raise ValueError("Unexpected historical evidence")
    out=Path("docs/hackfinity27/offline")
    out.mkdir(exist_ok=True)
    (out/"historical-comparison.pdf").write_bytes(report(a,brief,None))
    recipe=export(a,rows,"recipe")[0]
    replay,_=analyze(db,Filters.model_validate(json.loads(recipe)["filters"]))
    assert replay["groups"]==a["groups"] and replay["counts"]==a["counts"]
    (out/"comparison-recipe.json").write_bytes(recipe)
    evidence=dict(scope="Historical July screen, one sampling profile. No causal interpretation.",
                  **{k:v for k,v in event.items() if k not in ("bands","received","arrival","recent")},band=band)
    (out/"historical-screen.json").write_text(json.dumps(evidence,indent=2))
    print(a["counts"],brief["finding"],band["baseline"],band["delta"])


if __name__=="__main__":
    main()
