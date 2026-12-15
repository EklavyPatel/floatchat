from contextlib import asynccontextmanager
import asyncio
import importlib.util
import json
import os
import sys

TIMEOUT=12


def command():
    return sys.executable, ["-m","services.mcp.server"]


def child_environment():
    allowed={"PATH","LANG","LC_ALL","PYTHONUTF8","HOME","TMPDIR","DATA_DIR","VECTOR_ENABLED",
             "EMBEDDING_MODEL","EMBEDDING_REVISION","CHROMA_HOST","CHROMA_PORT","CHROMA_PATH",
             "HF_HOME","HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE","SSL_CERT_FILE","READ_DATABASE_URL"}
    child={name:value for name,value in os.environ.items() if name in allowed}
    if "READ_DATABASE_URL" not in child and os.getenv("DATABASE_URL"):
        child["READ_DATABASE_URL"]=os.environ["DATABASE_URL"]
    return child


async def wire_calls(calls):
    executable,args=command()
    proc=await asyncio.create_subprocess_exec(executable,*args,env=child_environment(),
                stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,limit=12_000_000)
    try:
        serial=0
        async def request(method,params=None,notify=False):
            nonlocal serial
            serial+=1
            envelope={"jsonrpc":"2.0","method":method,"params":params or {}}
            if not notify:
                envelope["id"]=serial
            proc.stdin.write(json.dumps(envelope).encode()+b"\n")
            await proc.stdin.drain()
            if notify:
                return None
            response=await proc.stdout.readline()
            if not response:
                raise RuntimeError("MCP service closed the connection")
            obj=json.loads(response)
            if obj.get("id")!=serial or "error" in obj:
                raise RuntimeError(obj.get("error",{}).get("message","Invalid MCP response"))
            return obj["result"]
        await request("initialize",{"protocolVersion":"2025-06-18","capabilities":{},
                       "clientInfo":{"name":"floatchat-api","version":"1.0.0"}})
        await request("notifications/initialized",notify=True)
        discovery=await request("tools/list")
        names=[t["name"] for t in discovery["tools"]]
        results=[]
        for name,arguments in calls:
            if name not in names:
                raise ValueError("Requested tool is unavailable.")
            result=await request("tools/call",{"name":name,"arguments":arguments})
            results.append(result["structuredContent"])
        return names,results
    finally:
        proc.stdin.close()
        try:
            await asyncio.wait_for(proc.wait(),2)
        except TimeoutError:
            proc.kill()
            await proc.wait()


async def sdk_calls(calls):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    executable,args=command()
    @asynccontextmanager
    async def streams():
        if url:=os.getenv("MCP_ENDPOINT"):
            from mcp.client.streamable_http import streamable_http_client
            async with streamable_http_client(url) as (reader,writer,_):
                yield reader,writer
        else:
            async with stdio_client(StdioServerParameters(command=executable,args=args,env=child_environment())) as pair:
                yield pair

    async with streams() as (reader,writer):
        async with ClientSession(reader,writer) as session:
            await session.initialize()
            names=[tool.name for tool in (await session.list_tools()).tools]
            results=[]
            for name,arguments in calls:
                if name not in names:
                    raise ValueError("Requested tool is unavailable.")
                output=await session.call_tool(name,arguments)
                if output.isError:
                    raise RuntimeError("MCP rejected the analysis plan.")
                results.append(output.structuredContent or json.loads(output.content[0].text))
            return names,results


async def call(*calls):
    sdk_available=importlib.util.find_spec("mcp")
    if os.getenv("MCP_ENDPOINT") and not sdk_available:
        raise RuntimeError("The MCP SDK is required for a configured HTTP endpoint.")
    transport=sdk_calls if sdk_available else wire_calls
    return await asyncio.wait_for(transport(calls),TIMEOUT)
