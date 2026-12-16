import asyncio
import gzip
import httpx
import pytest

from apps.api import accounts
from packages.ocean.contracts import PILOT_REGIONS
from pipelines.argo.sync import select_core


def test_comparison_and_isolation(client_factory):
    async def check():
        async with client_factory("argo") as c:
            pairs=(await c.get('/api/v1/surface-pairs')).json()["pairs"]
            assert len(pairs)==6
            for row in pairs:
                assert row['time'][:10]==row['grid']['date']
                assert row['distance_km']<=25 and abs(row['depth']-100)<=10
                assert row['difference']==pytest.approx(row['argo']-row['grid']['value'])
            assert (await c.get('/api/v1/surface-pairs?depth=501')).status_code==422
            watch=(await c.get('/api/v1/watch')).json()
            assert watch['newly_received']==watch['new_flags']==0
            before=(await c.get('/api/v1/catalog')).json()['snapshot']
            header='depth_m,variable,value,unit,qc\n'
            async def post(content):
                return await c.post('/api/v1/inspect-csv',json={'csv_text':header+content})
            data=(await post("1,TEMP,22,°C,1\n5,TEMP,18,°C,1\n6,TEMP,11,°C,4")).json()
            assert data['accepted']==2 and data['excluded']==1 and not data['verified']
            assert data['groups'][0]['median']==20
            for line in ['1,TEMP,NaN,°C,1','1,TEMP,22,K,1','1,TEMP,=2+3,°C,1',
                         '-1,TEMP,22,°C,1','1,TEMP,1,°C,1\n'*3001]:
                assert (await post(line)).status_code==422
            assert (await c.get('/api/v1/catalog')).json()['snapshot']==before
    asyncio.run(check())


def test_verified_identity_never_falls_back(client_factory,monkeypatch):
    monkeypatch.setenv("SUPABASE_PROJECT_REF","a"*20)
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY","sb_secret_test")
    assert not accounts.configuration()
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY","sb_publishable_test")
    def confirm(url,headers,json,**kw):
        assert url=='https://'+'a'*20+'.supabase.co/rest/v1/rpc/floatchat_workspace'
        assert headers['apikey']=='sb_publishable_test'
        ok=headers['Authorization'].endswith('x')
        assert json['op'] in ('create','projects')
        result={'id':'mock-project'} if json['op']=='create' else [{'id':'mock-project'}]
        return httpx.Response(200 if ok else 401,request=httpx.Request('POST',url),json=result)
    monkeypatch.setattr(accounts.httpx,'post',confirm)
    async def run():
        async with client_factory() as client:
            path='/api/v1/projects'
            auth={'authorization':'Bearer '+'x'*60}
            guest={'x-research-key':'0'*64}
            r=await client.post(path,headers=auth,json={'title':'Verified project'})
            assert r.status_code==200
            assert r.json()['id'] in {p['id'] for p in (await client.get(path,headers=auth)).json()}
            assert r.json()['id'] not in {p['id'] for p in (await client.get(path,headers=guest)).json()}
            bad={**guest,'authorization':'Bearer '+'a'*60}
            assert (await client.get(path,headers=bad)).status_code==401
    asyncio.run(run())


def test_optional_global_window(monkeypatch,tmp_path):
    (west,south,east,north)=next(iter(PILOT_REGIONS.values()))
    file=tmp_path/'index.gz'
    with gzip.open(file,'wt') as f:
        f.write('file,date,latitude,longitude,date_update\n')
        for year in [2022,2023]:
            f.write(f'coriolis/6901234/profiles/D6901234_001.nc,{year}0101101000,{(north+south)/2},{(west+east)/2},{year}0212100100\n')
    monkeypatch.setenv('ARGO_GLOBAL','1')
    assert [r['time'] for r in select_core(file,'https://example.org',2021,'20251231000000')]==['20230101101000']
