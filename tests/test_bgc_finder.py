import asyncio

from db import store
from packages.ocean.availability import bgc_profiles
from packages.ocean.contracts import BGC
from packages.ocean.query import profile
from pipelines.argo import pipeline, pilot


def test_bgc_joint_level_and_qc(tmp_path,monkeypatch):
    monkeypatch.setenv("DATABASE_URL",f"sqlite:///{tmp_path}/joint.db")
    db=store.engine()
    store.metadata.create_all(db)
    files=[(p,s) for p,s in pilot.sources() if p.name.startswith("SD")]
    manifest=pipeline.ingest(files,root=tmp_path,strict=True)
    result=bgc_profiles(db,manifest['revision'])
    assert not result["fixture"] and result["total"]==3
    best=result["profiles"][0]
    assert best["wmo"]=="5904395" and best["time"].startswith("2016-01-20")
    assert best["region"]=="South Pacific" and set(best["variables"])==BGC
    assert round(best["depth"],2)==31.34
    for qc in ["strict","delayed"]:
        for hit in bgc_profiles(db,qc=qc,parameter="DOXY")["profiles"]:
            data=profile(db,hit["id"],qc=qc)
            accepted={r["variable"] for r in data["rows"] if r["level"]==hit["level"]
                      and r["pressure_dbar"]==hit["pressure"] and r["qc"]=="1"}
            assert set(hit["variables"])==BGC & accepted
            assert "DOXY" in accepted
    assert bgc_profiles(db,parameter="PH_IN_SITU_TOTAL")["total"]==1
    for q in ["pH South Pacific", "dissolved oxygen nitrate 5904395", "Chlorophyll-a January 2016", "O₂ 2016-01-20"]:
        found=bgc_profiles(db,q=q)
        assert found["total"]==1 and found["profiles"][0]["id"]==best["id"]
    assert bgc_profiles(db,parameter="DOXY",q="pH Arctic")["total"]==0
    db.dispose()


def test_bgc_endpoint(client_factory):
    async def run():
        async with client_factory("argo") as c:
            endpoint="/api/v1/bgc"
            assert (await c.get(endpoint)).json()["profiles"]==[]
            assert (await c.get(endpoint+"?qc=bad")).status_code==422
            assert (await c.get(endpoint+"?parameter=TEMP")).status_code==422
        async with client_factory() as c:
            data=(await c.get(endpoint+"?parameter=DOXY")).json()
            assert data["fixture"] and data["total"]>0
            assert all("DOXY" in hit["variables"] for hit in data["profiles"])
    asyncio.run(run())


def test_search_keywords_and_pagination(client_factory):
    async def run():
        async with client_factory("argo") as c:
            async def search(q, **kwargs):
                r=await c.get('/api/v1/find',params=dict(q=q,**kwargs))
                assert r.status_code==200
                return r.json()
            result=await search('Salinity in Arabian Sea July 2019')
            assert result["parameter"]=="PSAL" and result["total"]==3
            assert all(h["time"].startswith("2019-07") and "PSAL" in h["variables"] for h in result["profiles"])
            exact=await search('WMO 2902269 2019-07-22 temperature')
            assert exact["total"]==1 and exact["parameter"]=="TEMP"
            assert (await search('oxygen Arabian Sea'))["total"]==0
            first=await search('temperature')
            second=await search('temperature',offset=20)
            assert len(first["profiles"])==len(second["profiles"])==20
            assert {h["id"] for h in first["profiles"]}.isdisjoint(h["id"] for h in second["profiles"])
            assert (await c.get('/api/v1/find',params={'q':'x'*121})).status_code==422
    asyncio.run(run())
