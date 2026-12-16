"""No real account, email, or hosted database needed."""
import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from apps.api import accounts
from db.store import engine
from db.watch import screens
from pipelines.argo import monitor

AUTH = {"authorization": "Bearer " + "t" * 60}
GUEST = {"x-research-key": "e" * 64}
RULE = dict(region="Arabian Sea", parameter="TEMP", low=50, high=100,
            metric="delta", direction="above", threshold=2)


def test_account_storage(client_factory, monkeypatch):
    monkeypatch.setenv("SUPABASE_PROJECT_REF", "a" * 20)
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    state = {}
    calls = []
    def post(url, headers, json, **kwargs):
        assert headers["apikey"] == "sb_publishable_test"
        req = httpx.Request("POST",url)
        if url.endswith("_ready"):
            assert "Authorization" not in headers
            return httpx.Response(200,request=req,json=1)
        assert headers["Authorization"] == AUTH["authorization"]
        op, data = json["op"], json["payload"]
        calls.append(op)
        if op == "save_preferences":
            state["prefs"] = data["data"]
        if op == "save_rule":
            state["rule"] = dict(data["data"], id="r")
        result = {"preferences":state.get("prefs",{}),"save_preferences":state.get("prefs"),
                  "rules":{"rules":[state.get("rule")],"history":[]},"delete_rule":{"removed":True},
                  "save_rule":{"id":"r"},"add":{"saved":True},"detail":{"role":"owner"},
                  "delete_project":{"removed":True},"invite":{"token":"a"*64},
                  "join":{"id":"p"},"revoke":{"revoked":True}}[op]
        return httpx.Response(200,request=req,json=result)
    monkeypatch.setattr(accounts.httpx, "post", post)
    async def run():
        prefs = dict(name="My ocean",language="hi-IN",region="Hawaii",parameter="DOXY")
        async with client_factory() as client:
            assert (await client.get("/api/v1/account")).json()["ready"]
            path="/api/v1/preferences"
            assert (await client.get(path, headers=GUEST)).status_code == 401
            client.headers.update(AUTH)
            assert (await client.post(path,json=dict(prefs,region="Other"))).status_code == 422
            assert (await client.post(path,json=prefs)).json() == prefs
            assert (await client.post("/api/v1/rules",json=dict(RULE,channel="email"))).status_code == 403
            assert (await client.post("/api/v1/rules",json=RULE)).json()["id"] == "r"
        # A fresh application instance, browser cookie and SQL session.
        async with client_factory() as client:
            client.headers.update(AUTH)
            assert (await client.get(path)).json() == prefs
            assert (await client.get("/api/v1/rules")).json()["rules"][0]["threshold"] == 2
            assert (await client.delete("/api/v1/rules/r")).json()["removed"]
            p="/api/v1/projects/p"
            assert (await client.post(p,json={"note":"saved"})).json()["saved"]
            assert (await client.get(p)).json()["role"] == "owner"
            token=(await client.post(p+"/invite?role=viewer")).json()
            assert (await client.post("/api/v1/projects/join",json=token)).json()["id"]=="p"
            assert (await client.delete(p+"/members")).json()["revoked"]
            assert (await client.delete(p)).json()["removed"]
            assert calls[-6:]==["add","detail","invite","join","revoke","delete_project"]
    asyncio.run(run())


def test_cloud_outage_keeps_guest_separate(client_factory, monkeypatch):
    monkeypatch.setattr(accounts,"configuration",lambda:dict(url="https://example.invalid",key="public"))
    def down(*a, **kw):
        raise httpx.ConnectTimeout("private diagnostic")
    monkeypatch.setattr(accounts.httpx,"post",down)
    async def run():
        async with client_factory() as client:
            assert not (await client.get("/api/v1/account")).json()["ready"]
            path="/api/v1/projects"
            failed=await client.post(path,headers={**AUTH,**GUEST},json={"title":"private"})
            assert failed.status_code == 503 and "private diagnostic" not in failed.text
            assert (await client.get(path,headers=GUEST)).json() == []
            project=(await client.post(path,headers=GUEST,json={"title":"temporary"})).json()["id"]
            assert (await client.delete(path+"/"+project,headers=GUEST)).json()["removed"]
    asyncio.run(run())


def test_match_recent_arrivals_and_retry(monkeypatch):
    db=engine(url="sqlite:///:memory:")
    screens.create(db)
    now=datetime.now(timezone.utc)
    stamp=lambda n:(now-timedelta(days=n)).isoformat()
    with db.begin() as con:
        for key,age,measured,delta in [("before",6,6,3),("old",1,60,3),("latest",1,2,3),
                                        ("prior",2,3,5),("below",0,1,1)]:
            record=dict(profile=key,revision="rev",parameter="TEMP",regions=["Arabian Sea"],
                        received=stamp(age),measured=stamp(measured),bands=[
                            dict(low=50,high=75,delta=delta,contributors=["private detail"]),
                            dict(low=75,high=100,delta=delta-.2)])
            con.execute(screens.insert().values(profile=key,revision="rev",parameter="TEMP",
                        received=stamp(age),measured=stamp(measured),data=record))
    class Client:
        attempts=0
        def post(self,url,json,**kw):
            req=httpx.Request("POST","https://example.invalid"+url)
            if json["op"]=="page":
                result=[dict(id=k,data=v,version="v",changed=stamp(4)) for k,v in enumerate(
                    [RULE,dict(RULE,paused=True),dict(RULE,parameter="PSAL"),{}])]
            else:
                self.attempts+=1
                if self.attempts==1:
                    raise httpx.ReadTimeout("retry")
                event=json["payload"]["event"]
                assert event["profile"]=="latest" and event["matches"]==2
                assert "contributors" not in event["bands"][0]
                result={"stored":self.attempts==2}
            return httpx.Response(200,request=req,json=result)
    monkeypatch.setattr(monitor,"sleep",lambda _:None)
    client=Client()
    manifest=dict(revision="rev",fixture=False)
    assert monitor.dispatch(client,manifest,db,now)==1
    assert monitor.dispatch(client,manifest,db,now)==0
    assert monitor.dispatch(client,dict(manifest,fixture=True),db,now)==0
    assert client.attempts==3
    db.dispose()


def test_pre_activation_requires_explicit_temporary_session(client_factory, monkeypatch):
    monkeypatch.setattr(accounts,"configuration",lambda:dict(url="https://example.invalid",key="public"))
    def missing(url, **kw):
        return httpx.Response(404,request=httpx.Request("POST",url),json={"code":"PGRST202"})
    def verify(url,headers,**kw):
        assert url.endswith("/auth/v1/user")
        return httpx.Response(200 if headers["Authorization"]==AUTH["authorization"] else 401,
            request=httpx.Request("GET",url),json={"id":"735ac03a-ef58-4bd4-871b-508887e609f5",
                                                 "email_confirmed_at":"2025-02-01"})
    monkeypatch.setattr(accounts.httpx,"post",missing)
    monkeypatch.setattr(accounts.httpx,"get",verify)
    async def run():
        async with client_factory() as client:
            assert (await client.get("/api/v1/account")).json()["temporary"]
            path="/api/v1/projects"
            legacy=path+"?storage=temporary"
            assert (await client.get(path,headers=AUTH)).status_code==503
            created=await client.post(legacy,headers=AUTH,json={"title":"Earlier collection"})
            assert created.json()["id"] in {r["id"] for r in (await client.get(legacy,headers=AUTH)).json()}
            assert (await client.get(legacy,headers=GUEST)).json()==[]
            bad=dict(GUEST,authorization="Bearer "+"z"*60)
            assert (await client.get(legacy,headers=bad)).status_code==401
    asyncio.run(run())
