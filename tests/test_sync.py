import gzip
import json
import shutil
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from db import store
from pipelines.argo import pipeline as p, sync


def test_yearly_picks_include_other_months_and_reject_future(tmp_path):
    index = tmp_path / "core.gz"
    rows = "file,date,latitude,longitude,date_update\n"
    for i,(stamp,lon) in enumerate([("202106",64),("202112",64),("202112",89),("202112",30),("202202",64)]):
        rows += f"aoml/2900000/profiles/R2900000_00{i}.nc,{stamp}01120000,15,{lon},20230101000000\n"
    index.write_bytes(gzip.compress(rows.encode()))
    result = sync.select_core(index,"https://example.org",2021,"20220101000000")
    assert [r["region"] for r in result] == ["Arabian Sea","Bay of Bengal"]
    assert all(r["time"].startswith("202112") for r in result)


def test_update_retains_real_profiles_and_recovers_from_outage(tmp_path,monkeypatch):
    url = f"sqlite:///{tmp_path}/sync.db"
    monkeypatch.setenv("DATABASE_URL",url)
    db = store.engine()
    store.metadata.create_all(db)
    originals = p.local_sources(p.ARCHIVE)
    parent = p.ingest(originals[:2],root=tmp_path,strict=True)
    monkeypatch.setattr(sync.shutil,"disk_usage",lambda _:SimpleNamespace(free=10**10))
    def offline(*args):
        raise RuntimeError("offline")
    monkeypatch.setattr(p,"download",offline)
    with pytest.raises(RuntimeError):
        sync.run(tmp_path,2021)
    with db.connect() as con:
        assert store.snapshot(con)["revision"]==parent["revision"]
    assert json.loads((tmp_path/"sync-status.json").read_text())["state"]=="failed"
    # Replay a tiny index and authentic archived bytes without a network connection.
    source = originals[2][0]
    def replay(url,path,limit):
        path.parent.mkdir(parents=True,exist_ok=True)
        if url.endswith(".gz"):
            path.write_bytes(gzip.compress(b"file,date,latitude,longitude,date_update\n"
                b"csio/2902696/profiles/D2902696_001.nc,20191201120000,15,62,20210101000000\n"))
        else:
            shutil.copyfile(source,path)
    monkeypatch.setattr(p,"download",replay)
    sync.run(tmp_path,2019)
    with db.connect() as con:
        active = store.snapshot(con)
        assert parent["record_hashes"].keys() < active["record_hashes"].keys()
        assert store.snapshot(con,parent["revision"]) == parent
    sync.run(tmp_path,2019)
    with db.connect() as con:
        assert len(con.scalars(select(store.snapshots.c.revision)).all())==2
    monkeypatch.setattr(p,"download",offline)
    assert sync.run(tmp_path,2019,True)>0
    assert json.loads((tmp_path/"sync-status.json").read_text())["state"]=="ok"
    db.dispose()


def test_targeted_months_use_distinct_floats_without_overriding_annual_coverage(tmp_path):
    index=tmp_path/"core.gz"
    lines=["file,date,latitude,longitude,date_update"]
    for wmo in range(2900010,2900017):
        for cycle,month in enumerate(["01","03","07","12"]):
            lat=0 if month=="03" else 15
            lines.append(f"csio/{wmo}/profiles/D{wmo}_{cycle:03}.nc,2023{month}15120000,{lat},65,20250101120000")
    index.write_bytes(gzip.compress(("\n".join(lines)+"\n").encode()))
    data=sync.select_core(index,"https://example.org",2021,"20260101000000")
    assert len(data)==len({r["path"] for r in data})==14
    for month in ["01","03","07"]:
        assert len({r["path"].split("/")[2] for r in data if r["time"][4:6]==month})==(5 if month=="03" else 4)
    assert not sync.select_core(index,"https://example.org",2024,"20260101000000")


def test_historical_sampling_is_local_seasonal_and_bounded(tmp_path):
    index = tmp_path / "core.gz"
    lines = ["file,date,latitude,longitude,date_update"]
    for i,(month,x) in enumerate([("200307",62),("200407",62),("200407",62.1),
                                   ("200407",62.22),("201802",64),("201802",62),
                                   ("201807",62),("201808",62),("201907",62)]):
        wmo = 2900100+i
        lines.append(f"csio/{wmo}/profiles/D{wmo}_001.nc,{month}15120000,15.5,{x},20250101120000")
    index.write_bytes(gzip.compress(("\n".join(lines)+"\n").encode()))
    picks = sync.select_core(index,"https://example.org",2021,"20260101000000",baseline=True)
    assert [r["time"][:6] for r in picks] == ["200407","200407","201802","201807"]
    assert "2900103" in picks[0]["path"]


def test_atlantic_and_pacific_pilots_are_july_only(tmp_path):
    index = tmp_path / "world.gz"
    lines = ["file,date,latitude,longitude,date_update"]
    for i,(lat,lon) in enumerate([(32,-64),(21,-158),(45,-64)]):
        for cycle,month in enumerate(["202307","202308","202407"]):
            wmo=2901010+i
            lines.append(f"aoml/{wmo}/profiles/D{wmo}_{cycle:03}.nc,{month}14120000,{lat},{lon},20250101000000")
    index.write_bytes(gzip.compress(("\n".join(lines)+"\n").encode()))
    result=sync.select_core(index,"https://example.org",2021,"20260101000000")
    assert [(s["region"],s["time"][:6]) for s in result]==[("Bermuda","202307"),("Hawaii","202307")]
