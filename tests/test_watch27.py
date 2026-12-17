import asyncio
from pathlib import Path

import pytest
from sqlalchemy import select

from db.watch import alerts
from packages.ocean.watch import Rule, season, parse_rule, notify
from packages.ocean.science import select_value
from pipelines.argo.pilot import sources
from pipelines.argo.netcdf import parse
from packages.ocean.contracts import BGC,PILOT_REGIONS

REQUEST="Notify me whenever the temperature between 50 and 100 metres in the Arabian Sea exceeds its seasonal baseline by 2°C."


def test_real_bgc():
    path,s=next((p,s) for p,s in sources() if p.name=="SD5904395_100.nc")
    p=next(parse(path,s,bounds=PILOT_REGIONS[s["region"]]))
    good={o["variable"]:o for o in p["observations"] if o["variable"] in BGC and select_value(p,o,"strict")[0]}
    assert set(good)==BGC
    for o in good.values():
        assert select_value(p,o,"strict")[0]["value_field"]=="adjusted"
        for change in [dict(adjusted_qc="4"),dict(pressure_adjusted_qc="4"),dict(mode="R"),dict(source_unit="ppm")]:
            assert select_value(p,dict(o,**change),"strict")[0] is None


def test_rule_and_season(databases):
    r=parse_rule(REQUEST)
    assert r.region=="Arabian Sea" and r.threshold==2 and r.metric=="delta"
    with pytest.raises(ValueError):
        parse_rule(REQUEST.replace("°C","kg"))
    peers=[(dict(time=str(2000+i),wmo=str(i)),i) for i in range(6)]
    assert season(11,peers[:4])["status"]=="insufficient"
    assert season(20,peers)["status"]=="high"
    assert season(3,peers)["status"]=="within"
    event=dict(parameter="TEMP",profile="a",regions=["Arabian Sea"],bands=[dict(low=50,delta=3),dict(low=75,delta=4)])
    with databases["fixture"][0].begin() as c:
        for t in (1,2,100000):
            notify(c,"r","test",r,event,t)
        notify(c,"r","test",r,dict(event,profile="b"),100001)
        records=c.execute(select(alerts).where(alerts.c.owner=="test")).all()
        assert len(records)==2 and records[0].data["matches"]==2
        assert records[0].data["event"]["bands"][0]["low"]==75


def test_rules_private(client_factory):
    async def run():
        async with client_factory("argo") as c:
            u="/api/v1/rules"
            a={"x-research-key":"a"*64}
            b={"x-research-key":"b"*64}
            assert (await c.get(u)).status_code==401
            rule=(await c.post(u+"/parse",json=dict(message=REQUEST))).json()
            item=(await c.post(u,headers=a,json=rule)).json()
            assert not (await c.get(u,headers=b)).json()["rules"]
            assert (await c.post(u,headers=a,json=dict(rule,channel="email"))).status_code==403
            assert (await c.post(u+"?id="+item["id"],headers=a,json=dict(rule,paused=True))).json()["paused"]
            assert (await c.delete(u+"/"+item["id"],headers=b)).status_code==404
            assert (await c.delete(u+"/"+item["id"],headers=a)).status_code==200
            assert (await c.get("/api/v1/watch?severity=all")).json()["profiles"]>0
    asyncio.run(run())


def test_bounded_agent_and_roles(client_factory):
    async def run():
        async with client_factory("argo") as c:
            f=(await c.get("/api/v1/catalog")).json()["default"]
            agent="/api/v1/investigate"
            assert (await c.post(agent,json=dict(context=f,objective="Invent a temperature reading"))).status_code==422
            a=await c.post(agent,json=dict(context=f,objective="Investigate whether the Arabian Sea has experienced unusual subsurface warming"))
            assert a.status_code==200,a.text[:240]
            analysis=a.json()["analysis"]
            assert analysis["filters"]["depth_min"]==25
            u="/api/v1/projects"
            key=lambda x:{"x-research-key":x*64}
            owner=key("3")
            pid=(await c.post(u,headers=owner,json=dict(title="Arabian Sea"))).json()["id"]
            p=u+"/"+pid
            data=dict(analysis_id=analysis["id"],note="Readings")
            assert (await c.post(p,headers=owner,json=data)).status_code==200
            for k,role in (("4","viewer"),("5","editor")):
                assert (await c.get(p,headers=key(k))).status_code==404
                invite=(await c.post(p+"/invite?role="+role,headers=owner)).json()
                assert (await c.post(u+"/join",headers=key(k),json=invite)).status_code==200
                assert (await c.post(u+"/join",headers=key("6"),json=invite)).status_code==404
                detail=(await c.get(p,headers=key(k))).json()
                assert detail["entries"][-1]["recipe"]==analysis["filters"]
                assert (await c.post(p,headers=key(k),json=data)).status_code==(404 if role=="viewer" else 200)
                assert (await c.post(p+"/invite?role=editor",headers=key(k))).status_code==404
            assert (await c.delete(p+"/members",headers=owner)).status_code==200
            assert (await c.get(p,headers=key("4"))).status_code==404
    asyncio.run(run())


def test_streamed_size_and_child(client_factory,monkeypatch):
    from services.mcp.client import child_environment
    monkeypatch.setenv('PRIVATE_TEST_SECRET','test')
    monkeypatch.setenv('WATCH_EMAIL_PASSWORD','test')
    assert not set(child_environment()) & {'PRIVATE_TEST_SECRET','WATCH_EMAIL_PASSWORD'}
    async def run():
        async def chunks():
            for _ in range(3):
                yield b" "*60000
        async with client_factory('argo') as client:
            assert (await client.post('/api/v1/search',content=chunks())).status_code==413
    asyncio.run(run())


def test_delivery_is_bounded_and_opt_in(databases,monkeypatch):
    from pipelines.argo import deliver
    from db.watch import rules
    from unittest.mock import Mock
    import httpx
    db=databases["fixture"][0]
    operator="f"*64
    monkeypatch.setenv("WATCH_OPERATOR_HASH",operator)
    monkeypatch.delenv("WATCH_ENABLE_DELIVERY",raising=False)
    monkeypatch.setenv("WATCH_TELEGRAM_TOKEN","stub")
    monkeypatch.setenv("WATCH_CHAT_ID","stub")
    post=Mock(return_value=Mock(is_success=True,json=lambda:{"ok":True}))
    monkeypatch.setattr(httpx,"post",post)
    for k in ("FROM","TO","HOST","USER","PASSWORD"):
        monkeypatch.setenv("WATCH_EMAIL_"+k,"example@example.invalid")
    smtp=Mock()
    smtp.return_value.__enter__=Mock(return_value=smtp)
    smtp.return_value.__exit__=Mock(return_value=False)
    monkeypatch.setattr(deliver.smtplib,"SMTP_SSL",smtp)
    with db.begin() as con:
        for kind in ("telegram","email"):
            r=parse_rule(REQUEST).model_copy(update={"channel":kind})
            con.execute(rules.insert().values(id=kind,owner=operator,created=1,data=r.model_dump()))
            notify(con,kind,operator,r,dict(profile="test",parameter="TEMP",unit="°C",wmo="test",measured="test",
                regions=["Arabian Sea"],bands=[dict(low=50,high=75,value=25,delta=3)]),2)
    deliver.deliver(db)
    assert not post.called and not smtp.called
    monkeypatch.setenv("WATCH_ENABLE_DELIVERY","1")
    deliver.deliver(db)
    deliver.deliver(db)
    post.assert_called_once()
    smtp.send_message.assert_called_once()
    with db.connect() as con:
        assert list(con.scalars(select(alerts.c.delivery).where(alerts.c.owner==operator)))==["sent","sent"]


def test_bounded_bgc_index(tmp_path):
    import gzip
    from pipelines.argo.sync import select_bgc
    f=tmp_path/"idx.gz"
    with gzip.open(f,"wt") as out:
        out.write("file,date,latitude,longitude,parameters,parameter_data_mode,date_update\n")
        for i,mode in enumerate(["DD","RA","RR","R"]):
            out.write(f"aoml/5904395/profiles/SD5904395_00{i}.nc,2023010{i+1}000000,-39,-153,PRES DOXY,{mode},20240201000000\n")
    rows=select_bgc(f,"https://example.invalid",2021,"20240501000000")
    assert len(rows)==1 and rows[0]["region"]=="South Pacific" and rows[0]["path"].endswith("001.nc")


def test_arrival_screening_and_corrections(databases):
    # Isolated transaction with constructed data for notification behavior only.
    from db.watch import screens,rules
    from packages.ocean.watch import publish_watch
    from packages.ocean.science import depth_m
    db=databases['fixture'][0]
    rule=parse_rule(REQUEST).model_copy(update={"metric":"value","threshold":20})
    observation=dict(variable="TEMP",pressure_mode="R",mode="R",pressure_raw=65,pressure_raw_qc="1",
                     raw=22,raw_qc="1",source_unit="degree_Celsius")
    def profile(id,when):
        return dict(id=id,wmo="test",lat=15,lon=64,time=when+"T00:00:00+00:00",time_qc="1",
                    position_qc="1",source_file="test",observations=[observation])
    assert 50<depth_m(65,15)<75
    with db.connect() as con:
        con.execute(rules.insert().values(id="arrival",owner="demo",created=1,data=rule.model_dump()))
        current=None
        dataset=[profile("first","2024-01-01")]
        for idx in range(3):
            if idx==1:
                dataset.extend([profile("second","2024-01-02"),profile("historic","2012-01-02")])
            nxt=dict(revision="test"+str(idx),fixture=False,published=f"2024-01-0{idx+2}T00:00:00+00:00",
                record_hashes={p["id"]:str(idx) for p in dataset})
            publish_watch(con,nxt,dataset,current)
            current=nxt
        events=con.scalars(select(alerts.c.data).where(alerts.c.owner=="demo")).all()
        assert len(events)==1 and events[0]["event"]["profile"]=="second"
        last=con.scalar(select(screens.c.data).where(screens.c.profile=="second",screens.c.revision=="test2"))
        assert last["received"].startswith("2024-01-03") and last["arrival"]=="corrected"
        con.rollback()


def test_historical_bgc_companion_and_joint_coverage(tmp_path):
    import gzip
    from pipelines.argo.sync import select_bgc
    idx=tmp_path/"synthetic.gz"
    with gzip.open(idx,"wt") as f:
        f.write("file,date,latitude,longitude,parameters,parameter_data_mode,date_update\n")
        for i,year,mode in [(1,2009,"DDD"),(2,2024,"DDD"),(3,2025,"DDR"),(4,2026,"RRR")]:
            f.write(f"aoml/590439{i}/profiles/SD590439{i}_010.nc,{year}0101000000,-39,-153,PRES DOXY PH_IN_SITU_TOTAL,{mode},20260101000000\n")
    def pick(known):
        return select_bgc(idx,"https://example.invalid",2021,"20260201000000",
                          cycles={("5904391",10,"A")},known=known,limit=2)
    rows=pick({})
    assert [r["time"][:4] for r in rows]==["2009","2024"]
    assert [r["time"][:4] for r in pick({r["path"]:r["update"] for r in rows})]==["2025"]
