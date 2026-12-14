import asyncio
import csv
from io import BytesIO, StringIO
import json
from zipfile import ZipFile

from scipy.io import netcdf_file

from apps.api.conversation import output
from packages.ocean.contracts import REGIONS
from packages.ocean.query import polygon
from services.mcp.client import call


def test_main_conversation_and_evidence(client_factory):
    async def demo():
        async with client_factory() as c:
            cat=(await c.get("/api/v1/catalog")).json()
            requested=cat["default"]
            requested["area"]=polygon((60,10,74,21))
            r=await c.post("/api/v1/chat",json={"message":"Compare January and July 2023 temperature here to 500 m",
                                               "context":requested})
            assert r.status_code==200,r.text
            payload=r.json()
            assert payload["transport"]=="MCP" and payload["fixture"]
            a=payload["analysis"]
            assert a["filters"]["area"]==requested["area"]
            assert [p["start"] for p in a["filters"]["periods"]]==["2023-01-01","2023-07-01"]
            assert all(group["profiles"]>2 for group in a["groups"])
            assert a["difference"]
            b=next(x for x in a["groups"][0]["bins"] if not x["sparse"])
            evidence=(await c.get(f"/api/v1/analyses/{a['id']}/evidence",
                                  params={"group":0,"bin":b["bin"],"limit":2})).json()
            assert evidence["total"]==b["profile_count"] and len(evidence["profiles"])==2
            r=await c.post("/api/v1/chat",json={"message":"Now salinity","analysis_id":a["id"]})
            f=r.json()["analysis"]["filters"]
            assert f["variable"]=="PSAL"
            assert (f["periods"],f["area"],f["depth_max"])==(a["filters"]["periods"],a["filters"]["area"],500)
            r=await c.post("/api/v1/chat",json={"message":"What is the salinity in this region?","analysis_id":a["id"]})
            scoped=r.json()
            assert scoped["status"]=="complete" and scoped["transport"]=="MCP"
            assert scoped["analysis"]["filters"]==f
            for msg in ["Compare January and July","Find floats near here"]:
                r=await c.post("/api/v1/chat",json={"message":msg})
                assert r.json()["status"]=="clarify"
            r=await c.post("/api/v1/chat",json={"message":"Show salinity near the equator in March 2023"})
            assert r.json()["confirm_region"] and "5°S" in r.json()["message"]
            r=await c.post("/api/v1/chat",json={"message":"Show salinity near the equator in March 2023","confirm_region":True})
            assert r.json()["analysis"]["counts"]["profiles"]>0
            assert r.json()["analysis"]["filters"]["area"]==polygon(REGIONS["Equatorial Indian Ocean"])
            r=await c.post("/api/v1/chat",json={"message":"Invent a temperature reading"})
            assert r.json()["status"]=="unsupported" and not r.json().get("analysis")
    asyncio.run(demo())


def test_no_data_no_rewrite_and_isolation(client_factory):
    async def scenario():
        async with client_factory("argo") as c:
            first=(await c.get("/api/v1/catalog")).json()
            r=await c.post("/api/v1/chat",json={"message":"Compare January and July 2023 temperature in the Arabian Sea"})
            assert r.json()["status"]=="no_data"
            assert r.json()["analysis"]["filters"]["periods"][0]["start"]=="2023-01-01"
            filters={**first["default"],"area":polygon((76,20,79,22))}
            r=await c.post("/api/v1/search",json=filters)
            a=r.json()
            assert a["counts"]["rows"]==0 and a["profiles"]==[] and a["filters"]["area"]==filters["area"]
            isolated=await c.get(f"/api/v1/analyses/{a['id']}",headers={"Cookie":"floatchat_session="+"X"*43})
            assert isolated.status_code==404
            assert (await c.get(f"/api/v1/analyses/{a['id']}")).status_code==200
            assert (await c.post("/api/v1/search",json=filters,headers={"Origin":"https://unrelated.example"})).status_code==403
    asyncio.run(scenario())


def test_export_all_formats_and_recipe(client_factory):
    async def export():
        async with client_factory("argo") as c:
            desc=(await c.get("/api/v1/catalog")).json()
            a=(await c.post("/api/v1/search",json=desc["default"])).json()
            u=f"/api/v1/analyses/{a['id']}"
            expected=(await c.get(u+"/rows",params={"limit":2})).json()
            assert expected["total"]>2 and len(expected["rows"])==2
            for fmt in ("csv","tsv"):
                r=await c.get(u+"/export",params={"format":fmt})
                with ZipFile(BytesIO(r.content)) as zip_file:
                    data=zip_file.read(f"observations.{fmt}").decode("ascii" if fmt=="tsv" else "utf-8")
                    rows=list(csv.DictReader(StringIO(data),delimiter="\t" if fmt=="tsv" else ","))
                    meta=json.loads(zip_file.read("methods.json"))
                assert len(rows)==a["counts"]["rows"]
                assert {r["qc"] for r in rows}=={"1"}
                assert meta["filters"]==a["filters"] and not meta["synthetic_fixture"]
            nc=(await c.get(u+"/export?format=netcdf")).content
            with netcdf_file(BytesIO(nc),"r",mmap=False) as net:
                assert net.dimensions["obs"]==expected["total"]
                assert net.variables["value"].units==b"deg C"
                assert set(net.variables["qc"][:].ravel())=={b"1"}
                result_rows=[]
                for offset in range(0,expected["total"],100):
                    result_rows.extend((await c.get(u+"/rows",params={"limit":100,"offset":offset})).json()["rows"])
                api_values=sorted((r["value"],r["lon"],r["lat"],r["pressure_dbar"]) for r in result_rows)
                file_values=sorted(zip(net.variables["value"][:],net.variables["lon"][:],net.variables["lat"][:],
                                       net.variables["pressure_dbar"][:]))
                assert file_values==api_values
            png=await c.get(u+"/export?format=png")
            assert png.content.startswith(b"\x89PNG") and png.headers["content-type"]=="image/png"
            recipe=(await c.get(u+"/export?format=recipe")).json()
            restored=(await c.post("/api/v1/recipes",json=recipe)).json()
            assert restored["filters"]==a["filters"] and restored["counts"]==a["counts"]
            recipe["snapshot"]="missing"
            recipe["filters"]["snapshot"]="missing"
            assert (await c.post("/api/v1/recipes",json=recipe)).status_code==404
    asyncio.run(export())


def test_modes_mcp_discovery_and_validation(client_factory):
    async def timeout_model(*_):
        raise TimeoutError("provider is unavailable")

    async def fake_model(*_):
        return output("find_profiles",["PSAL"],[("2023-01-01","2023-02-01")],
                      depth_min=0,depth_max=150)

    async def scenario():
        async with client_factory(planner=fake_model) as c:
            names,_=await call()
            assert {"get_catalog","find_profiles","compare_profiles","search_metadata","nearest_floats"}<=set(names)
            r=await c.post("/api/v1/chat",json={"message":"a query handled by the fake provider"})
            assert r.json()["provider"]=="test model"
            assert r.json()["analysis"]["filters"]["variable"]=="PSAL"
            assert r.json()["transport"]=="MCP"
            try:
                await call(("find_profiles",{"filters":{"allow_arbitrary":"anything"}}))
            except Exception:
                pass
            else:
                raise AssertionError("MCP accepted an invalid filter")
        async with client_factory(planner=timeout_model) as c:
            r=await c.post("/api/v1/chat",json={"message":"Show temperature in January 2023"})
            assert r.json()["provider"].startswith("limited")
            assert r.json()["status"]=="complete"
    asyncio.run(scenario())


def test_bgc_scope_formats(client_factory):
    async def scenario():
        async with client_factory() as c:
            r=await c.post("/api/v1/chat",json={"message":"Compare oxygen and chlorophyll in the Arabian Sea over the last six months"})
            p=r.json()
            assert p["status"]=="no_data"
            assert p["analysis"]["filters"]["variable"]=="DOXY" and p["alternatives"][0]["filters"]["variable"]=="CHLA"
            assert "requires adjusted" in p["message"]
            r=await c.post("/api/v1/chat",json={"message":"Show oxygen in January 2023 in the Arabian Sea"})
            p=r.json()
            assert p["analysis"]["units"]==["µmol/kg"]
            assert p["fixture"]
    asyncio.run(scenario())


def test_named_area_comparison_and_session_recovery(client_factory,databases):
    from apps.api.main import create_app
    from httpx import ASGITransport, AsyncClient

    async def scenario():
        async with client_factory("argo") as c:
            r=await c.post("/api/v1/chat",json={"message":"Compare temperature in the Arabian Sea and Bay of Bengal July 2019"})
            assert r.status_code==200,r.text
            a=r.json()["analysis"]
            assert a["filters"]["periods"][1]["area"]==polygon(REGIONS["Bay of Bengal"])
            assert a["groups"][0]["profiles"]>0 and a["groups"][1]["profiles"]==0
            db,*_=databases["argo"]
            async with AsyncClient(base_url="http://floatchat.test",transport=ASGITransport(app=create_app(db)),
                                   cookies=c.cookies) as restarted:
                back=await restarted.get(f"/api/v1/analyses/{a['id']}")
                assert back.status_code==200
                assert back.json()["counts"]==a["counts"]
    asyncio.run(scenario())


def test_workspace_revalidates_scripts_and_styles(client_factory):
    async def check():
        async with client_factory() as client:
            for path in ("/", "/assets/start.js", "/assets/app.js?v=3", "/assets/map.js?v=3", "/assets/style.css?v=3"):
                response = await client.get(path)
                assert response.status_code == 200
                assert response.headers["cache-control"] == "no-cache"
    asyncio.run(check())


def test_daily_cell_evidence_and_export(client_factory):
    async def check():
        async with client_factory("argo") as client:
            catalog = (await client.get("/api/v1/catalog")).json()
            result = (await client.post("/api/v1/search", json=catalog["default"])).json()
            base = "/api/v1/analyses/" + result["id"]
            cell = (await client.get(base + "/time")).json()["cells"][0]
            params = {"utc_day": cell["date"], "bin": cell["bin"]}
            evidence = (await client.get(base + "/evidence", params=params)).json()
            table = (await client.get(base + "/rows", params=params)).json()
            assert evidence["total"] == cell["profiles"]
            assert evidence["count_rows"] == table["total"] > 0
            assert all(row["time"][:10] == cell["date"] for row in table["rows"])
            response = await client.get(base + "/export", params=params)
            with ZipFile(BytesIO(response.content)) as archive:
                data = next(name for name in archive.namelist() if name.endswith(".csv"))
                rows = list(csv.DictReader(StringIO(archive.read(data).decode())))
                assert len(rows) == table["total"]
                assert all(row["time"][:10] == cell["date"] for row in rows)
    asyncio.run(check())


def test_research_brief_and_pdf(client_factory):
    async def scenario():
        async with client_factory("argo") as c:
            f=(await c.get("/api/v1/catalog")).json()["default"]
            result=(await c.post("/api/v1/search",json=f)).json()
            path="/api/v1/analyses/"+result["id"]
            brief=(await c.get(path+"/briefing")).json()
            assert "B minus A" in brief["finding"]
            assert brief["history"]["status"]=="insufficient"
            assert brief["bands"][0] == brief["history"]
            assert len(brief["bands"]) > 1
            for band in brief["bands"]:
                assert band["observations"] > 0 and band["low"] < band["high"] <= result["filters"]["depth_max"]
                assert all(y < band["date"][:4] for y in band["years"])
            pdf=await c.get(path+"/export?format=pdf")
            assert pdf.headers["content-type"]=="application/pdf"
            assert pdf.content.startswith(b"%PDF") and b"%%EOF" in pdf.content[-25:]
            assert (await c.get(path+"/export?format=pdf&bin=0")).status_code==422
            async with client_factory("argo") as other:
                assert (await other.get(path+"/briefing")).status_code==404
                assert (await other.get(path+"/export?format=pdf")).status_code==404
    asyncio.run(scenario())


def test_robust_review_requires_time_spread_and_floats():
    from apps.api.briefing import screen
    peers=[(y,y%3,[y]*50) for y in range(5)]
    assert screen(12,peers)["status"]=="review"
    assert screen(3,peers)["status"]=="within"
    assert screen(12,peers[:4])["status"]=="insufficient"
    assert screen(12,[(y,1,[y]) for y in range(8)])["status"]=="insufficient"
    assert screen(12,[(y,y,[1]) for y in range(8)])["status"]=="insufficient"
