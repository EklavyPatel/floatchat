"""Local ASGI only. Four independent clients, no external provider or network."""
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from math import ceil
import os
from pathlib import Path
import resource
from threading import Barrier
from time import perf_counter
import anyio.to_thread
from httpx import AsyncClient,ASGITransport


def run():
    for k in ("GEMINI_API_KEY","MCP_ENDPOINT","VECTOR_ENABLED","ANALYSIS_DATABASE_URL","READ_DATABASE_URL","DATABASE_URL"):
        os.environ.pop(k,None)
    from apps.api.main import app
    from db.store import engine,snapshot
    from sqlalchemy import select,func
    from db.watch import screens
    db=engine()
    with db.connect() as con:
        rev=snapshot(con)["revision"]
        timings=[]
        for _ in range(40):
            start=perf_counter()
            con.scalar(select(func.count()).select_from(screens).where(screens.c.revision==rev,screens.c.parameter=="TEMP"))
            timings.append((perf_counter()-start)*1000)

    async def inline(func,*args,**kwargs):
        return func(*args)
    anyio.to_thread.run_sync=inline
    users=4
    barrier=Barrier(users)
    def connect():
        return AsyncClient(transport=ASGITransport(app=app,raise_app_exceptions=False),base_url="http://local/api/v1/")
    async def exercise():
        logs=[]
        async with connect() as c:
            cat=(await c.get("catalog")).json()
            barrier.wait(timeout=15)
            async def hit(path,payload=None):
                then=perf_counter()
                r=await c.request("POST" if payload else "GET",path,json=payload)
                logs.append((path,r.status_code,1000*(perf_counter()-then)))
                return r
            for _ in range(5):
                await hit("catalog")
                await hit("positions")
                await hit("search",cat["default"])
                await hit("watch")
            await hit("chat",dict(message=cat["prompts"][0]))
            a=await hit("investigate",dict(context=cat['default'],objective="Investigate unusual subsurface warming in the Arabian Sea"))
            if a.is_success:
                await hit("analyses/"+a.json()["analysis"]["id"]+"/export?format=pdf")
        return logs
    def work(i):
        return asyncio.run(exercise())
    start=perf_counter()
    with ThreadPoolExecutor(users) as pool:
        results=list(pool.map(work,range(users)))
    elapsed=perf_counter()-start
    async def burst():
        async with connect() as c:
            f=(await c.get("catalog")).json()["default"]
            return Counter([(await c.post("search",json=f)).status_code for _ in range(26)])
    def stats(xs):
        return dict(samples=len(xs),**{f"p{p}_ms":round(sorted(xs)[ceil(len(xs)*p/100)-1],3) for p in (50,95,99)})
    logs=sum(results,[])
    stats_by_path={}
    for path in sorted({r[0].split("/")[0] for r in logs}):
        entries=[r for r in logs if r[0].split("/")[0]==path]
        stats_by_path[path]=dict(stats([r[2] for r in entries]),statuses=Counter(r[1] for r in entries))
    summary=dict(revision=rev,clients=users,seconds=round(elapsed,3),requests=len(logs),
        requests_s=round(len(logs)/elapsed,2),errors=sum(r[1]>=400 for r in logs),
        completed=sum(len(log)==23 and all(r[1]==200 for r in log) for log in results),
        timings=stats_by_path,db_count=stats(timings),workflow_ms=stats([sum(r[2] for r in log) for log in results]),
        burst_26=asyncio.run(burst()),peak_process_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2))
    print(json.dumps(summary,indent=2))
    Path("docs/hackfinity27/load.json").write_text(json.dumps(summary,indent=2))


if __name__=="__main__":
    run()
