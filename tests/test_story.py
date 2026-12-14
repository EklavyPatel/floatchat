import json
from pathlib import Path

from apps.api.conversation import limited_plan, apply
from datetime import date
from packages.ocean.contracts import Filters, REGIONS
from packages.ocean.query import analyze, catalog, polygon


def test_international_plan_has_two_distinct_windows():
    plan=limited_plan("Compare temperature in Bermuda and Hawaii in July 2023 to 500 m",None,date(2026,12,14))
    default=Filters(periods=[{"start":"2019-02-01","end_exclusive":"2019-03-01"}])
    filters=apply(plan,None,default)[0]
    assert plan.action=="compare_areas" and filters.variable=="TEMP"
    assert filters.area.model_dump(mode="json")==polygon(REGIONS["Bermuda"])
    assert filters.periods[1].area.model_dump(mode="json")==polygon(REGIONS["Hawaii"])
    assert all(str(p.start)=="2023-07-01" for p in filters.periods)


def test_story_reproduces_profile_medians(databases):
    source=Path("apps/web/assets/story-data.js").read_text()
    data=json.loads(source.split("=",1)[1].strip().removesuffix(";"))
    db=databases["argo"][0]
    for code,series in data["series"].items():
        result,_=analyze(db,Filters(**{**catalog(db)["default"],"variable":code,"wmo":data["wmo"]}))
        assert result["counts"]["rows"]==series["count"]
        assert result["counts"]["profiles"]==6
        assert [p["path"] for p in result["sources"]]==data["sources"]
        for idx,group in enumerate(result["groups"]):
            assert [b["median"] for b in group["bins"]]==series["medians"][idx]
            assert [b["profile_count"] for b in group["bins"]]==series["profiles"][idx]
