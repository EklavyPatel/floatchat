"""Measure real archive operations through the API using in-process ASGI transport."""
import asyncio
from copy import deepcopy
import json
import socket
from statistics import median
from time import perf_counter

import anyio.to_thread
from httpx import ASGITransport, AsyncClient

from apps.api.main import app


async def main():
    # The managed development runner can deny loopback sockets. No external calls are needed.
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
    except PermissionError:
        async def inline(func,*args,**kwargs):
            return func(*args)
        anyio.to_thread.run_sync=inline
    async with AsyncClient(transport=ASGITransport(app=app),base_url="http://bench.local") as c:
        catalog=(await c.get("/api/v1/catalog")).json()
        f=catalog["default"]
        ordinary=deepcopy(f)
        ordinary["periods"]=f["periods"][:1]
        ordinary["view"]="profile"
        timings={}
        for name,url,body,repeats in [
            ("single period search","/api/v1/search",ordinary,5),
            ("comparison","/api/v1/search",f,5),
            ("limited conversation over MCP","/api/v1/chat",{"message":catalog["prompts"][0]},5),
        ]:
            elapsed=[]
            for _ in range(repeats):
                start=perf_counter()
                response=await c.post(url,json=body)
                response.raise_for_status()
                elapsed.append((perf_counter()-start)*1000)
            result=response.json()
            counts=result.get("analysis",result)["counts"]
            timings[name]={"runs":repeats,"median_ms":round(median(elapsed),1),"max_ms":round(max(elapsed),1),
                           "profiles":counts["profiles"],"readings":counts["rows"],
                           "transport":result.get("transport","ASGI")}
        print(json.dumps({"snapshot":catalog["snapshot"]["revision"],"profiles":catalog["snapshot"]["profiles"],
                          "floats":catalog["snapshot"]["floats"],"timings":timings},indent=2))

if __name__=="__main__":
    asyncio.run(main())
