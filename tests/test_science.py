from datetime import date

import pytest

from packages.ocean.contracts import Filters, Polygon, rectangle
from packages.ocean.query import aggregate, evidence_bin, nearest
from packages.ocean.science import depth_m, select_value
from pipelines.argo.netcdf import parse
from pipelines.argo.pipeline import local_sources


def test_depth_matches_published_gsw_reference():
    observed=[depth_m(p,4) for p in [10,50,125,250,600,1000]]
    assert observed==pytest.approx([9.9445834469453,49.718089701255,124.2726219409978,
                                   248.4700576548589,595.8253480356214,992.0919060719987],abs=1e-9)


def test_polygon_edge_axis_and_validation():
    box=Polygon(coordinates=[rectangle(52,8,76,25)])
    for point in [(52,18),(76,25),(65,12)]:
        assert box.contains(point)
    assert not box.contains((18,52))
    with pytest.raises(ValueError):
        Polygon(coordinates=[[(0,0),(2,3),(0,3),(3,0),(0,0)]])


def test_per_profile_weighting_and_bin_boundaries():
    f=Filters(periods=[dict(start="2023-01-01",end_exclusive="2023-02-01")],depth_max=50)
    assert [evidence_bin(z,f) for z in (0,24.999,25,50)]==[0,0,1,1]
    rows=[dict(bin=0,profile_id="a",wmo="1",value=10,unit="°C")]*100+[
          dict(bin=0,profile_id="b",wmo="2",value=20,unit="°C"),
          dict(bin=0,profile_id="c",wmo="3",value=30,unit="°C")]
    b=aggregate(rows,f)[0]
    assert (b["median"],b["profile_count"],b["float_count"],b["sparse"])==(20,3,3,False)
    rows[-1]["unit"]="K"
    assert aggregate(rows,f)[0]["median"] is None


def test_modes_fill_missing_bad_flags_and_independence(databases):
    _,_,root,*_=databases["fixture"]
    file,source=local_sources(root)[0]
    p=next(parse(file,source,fixture=True))
    raw=next(o for o in p["observations"] if o["variable"]=="TEMP" and o["level"]==0)
    sal=next(o for o in p["observations"] if o["variable"]=="PSAL" and o["level"]==0)
    oxy=next(o for o in p["observations"] if o["variable"]=="DOXY" and o["level"]==0)
    assert select_value(p,raw,"strict")[0]["value"]==raw["raw"]
    assert select_value(p,raw,"delayed")[0] is None
    assert select_value(p,dict(raw,mode="A",adjusted=None),"strict")[0] is None
    assert select_value(p,dict(raw,mode="D"),"strict")[0]["value"]==raw["adjusted"]
    assert select_value(p,dict(raw,mode="A"),"strict")[0]["value"]==raw["adjusted"]
    assert select_value(p,dict(raw,raw_qc="4"),"strict")[0] is None
    assert select_value(p,sal,"strict")[0] is not None
    assert oxy["mode"]=="D" and p["mode"]=="R"
    assert select_value(p,oxy,"strict")[0]["unit"]=="µmol/kg"
    assert select_value(p,dict(oxy,mode="R"),"strict")[1]=="BGC requires adjusted values"


def test_nearest_distinct_reported_positions(databases):
    db,*_=databases["fixture"]
    r=nearest(db,(64,14),date(2023,7,4),limit=8)
    assert len({p["wmo"] for p in r["positions"]})==8
    assert r["positions"]==sorted(r["positions"],key=lambda p:p["distance_km"])
    assert all(p["time"][:10]<"2023-07-04" for p in r["positions"])
    assert any(p["age_days"]>100 for p in nearest(db,(64,14),date(2024,1,1))["positions"])


def test_utc_edges_and_radius_scope(databases):
    from db.store import records, snapshot
    from packages.ocean.query import analyze
    db,*_=databases["fixture"]
    with db.connect() as con:
        m=snapshot(con)
        observed=records(con,m["revision"],start="2023-01-03",end="2023-01-12")
        assert observed and all(p["time"].startswith("2023-01-03") for p in observed)
    f=Filters(periods=[{"start":"2023-01-01","end_exclusive":"2023-02-01"}],
              point=(63,11.3),radius_km=8)
    result,_=analyze(db,f)
    assert result["counts"]["profiles"]==1
