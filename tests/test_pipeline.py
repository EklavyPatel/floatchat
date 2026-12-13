from hashlib import sha256
import gzip

import pytest
from sqlalchemy import func,select

from db import store
from pipelines.argo import pipeline
from pipelines.argo.pipeline import ARCHIVE, ingest, local_sources, spot_check


def test_genuine_observations_against_original_files(databases):
    db,m,_,_,_=databases["argo"]
    assert m["profiles"]==295 and m["floats"]==5 and not m["fixture"]
    files=local_sources(ARCHIVE)
    paths={s["path"]:path for path,s in files}
    for source in m["sources"]:
        assert sha256(paths[source["path"]].read_bytes()).hexdigest()==source["sha256"]
    with db.connect() as con:
        profiles={p["id"]:dict(p,observations=[]) for p in store.records(con,m["revision"])}
        for pid,o in store.readings(con,m["revision"],list(profiles)):
            if len(profiles[pid]["observations"])<30:
                profiles[pid]["observations"].append(o)
    checked=spot_check(profiles.values(),paths)
    assert len(checked)>=5
    assert len({c["profile"] for c in checked})>=2


def test_reimport_and_corrupt_file_preserve_revision(databases,monkeypatch,tmp_path):
    db,m,directory,root,url=databases["fixture"]
    monkeypatch.setenv("DATABASE_URL",url)
    count=lambda: _count(db,m["revision"])
    before=count()
    repeated=ingest(local_sources(directory),True,root,True)
    assert repeated["revision"]==m["revision"] and count()==before
    broken=tmp_path/"interrupted.nc"
    broken.write_bytes(b"CDF\x01 incomplete")
    with pytest.raises(ValueError):
        ingest(local_sources(tmp_path),root=root,strict=True)
    with db.connect() as con:
        assert store.snapshot(con)["revision"]==m["revision"]
    assert "interrupted.nc" in (root/"quarantine.json").read_text()


def _count(db,revision):
    with db.connect() as con:
        return con.scalar(select(func.count()).select_from(store.measurements).where(store.measurements.c.revision==revision))


def test_authoritative_revision_is_deduplicated(databases,monkeypatch,tmp_path):
    from scipy.io import netcdf_file
    import shutil

    db,m,directory,root,url=databases["fixture"]
    monkeypatch.setenv("DATABASE_URL",url)
    original=next(directory.glob("*.nc"))
    copy=tmp_path/"a-original.nc"
    updated=tmp_path/"b-updated.nc"
    shutil.copyfile(original,copy)
    shutil.copyfile(original,updated)
    with netcdf_file(updated,"a",mmap=False) as nc:
        nc.variables["TEMP"][0,0]=19.234
    result=ingest(local_sources(tmp_path),True,tmp_path,True)
    assert result["revision"]!=m["revision"]
    assert result["profiles"]==m["profiles"]
    with db.connect() as con:
        ps=store.records(con,result["revision"])
        target=next(p for p in ps if p["source_index"]==0)
        first=next(o for _,o in store.readings(con,result["revision"],[target["id"]],"TEMP") if o["level"]==0)
        assert first["raw"]==pytest.approx(19.234)
    # Reselect the shared fixture for subsequent tests.
    ingest(local_sources(directory),True,root,True)


def test_discovery_uses_s3_index_and_profile_prefixes_and_adjusted_bgc(tmp_path,monkeypatch):
    core_header = "file,date,latitude,longitude,ocean,profiler_type,institution,date_update\n"
    bgc_header = "file,date,latitude,longitude,ocean,profiler_type,institution,parameters,parameter_data_mode,date_update\n"
    core = "aoml/1900722/profiles/D1900722_001.nc,20230101010203,18,64,I,846,AO,20240203040506\n"
    raw = "aoml/1900722/profiles/SD1900722_001.nc,20230101010203,18,64,I,846,AO,PRES TEMP PSAL DOXY,DDDR,20240203040506\n"
    adjusted = "aoml/1900722/profiles/SD1900722_002.nc,20230701010203,18,64,I,846,AO,PRES TEMP PSAL DOXY,DDDA,20240203040506\n"
    urls = []

    def download(url,path,limit):
        urls.append(url)
        if not url.startswith(pipeline.S3_ROOT + "/idx/"):
            raise RuntimeError("Test mirror unavailable")
        contents = bgc_header+raw+adjusted if "synthetic-profile" in url else core_header+core
        path.write_bytes(gzip.compress(contents.encode()))

    monkeypatch.setattr(pipeline,"download",download)
    selected = pipeline.discover(tmp_path,2023)
    assert {source["url"] for source in selected} == {
        pipeline.S3_ROOT+"/dac/aoml/1900722/profiles/D1900722_001.nc",
        pipeline.S3_ROOT+"/dac/aoml/1900722/profiles/SD1900722_002.nc",
    }
    assert pipeline.S3_ROOT+"/idx/ar_index_global_prof.txt.gz" in urls
    assert pipeline.S3_ROOT+"/idx/argo_synthetic-profile_index.txt.gz" in urls


def test_cache_uses_original_index_revision_after_netcdf_metadata_changes(tmp_path,monkeypatch):
    source = dict(path="dac/aoml/1900722/profiles/D1900722_001.nc",url="https://example.invalid/profile.nc",
                  update="20240203040506")

    def download(url,path,limit):
        path.parent.mkdir(parents=True)
        path.write_bytes(b"staged profile")

    monkeypatch.setattr(pipeline,"download",download)
    [(file,cached)] = pipeline.fetch(tmp_path,[source])
    published = dict(cached,update="20240303040506")
    assert pipeline.cache_key(published) == file.parent.name
    assert cached["index_update"] == source["update"]


def test_bootstrap_keeps_active_real_snapshot(databases,monkeypatch,tmp_path):
    _,manifest,_,_,url = databases["argo"]
    monkeypatch.setenv("DATABASE_URL",url)

    def should_not_import(_):
        raise AssertionError("Startup should skip the bundled import when a real snapshot is active")

    monkeypatch.setattr(pipeline,"local_sources",should_not_import)
    assert pipeline.bootstrap_demo(tmp_path)["revision"] == manifest["revision"]
