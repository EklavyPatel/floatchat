"""Private stdio MCP. The SDK is used when installed; the offline transport speaks MCP JSON-RPC."""
from datetime import date
import json
import os
import sys

from pydantic import Field
from typing import Literal

from db.store import engine
from packages.ocean.contracts import Contract, Filters, Position, Variable
from packages.ocean.query import analyze, catalog, nearest, profile
from services.mcp.retrieval import retrieve

db=engine()


class SearchArgs(Contract):
    filters: Filters


class EvidenceArgs(Contract):
    filters: Filters
    bin: int = Field(ge=0,le=499)
    group: int = Field(ge=0,le=1)
    offset: int = Field(default=0,ge=0)
    limit: int = Field(default=20,ge=1,le=100)


class LocateArgs(Contract):
    point: Position
    cutoff: date
    snapshot: str | None=None


class ProfileArgs(Contract):
    profile_id: str=Field(pattern=r"^[a-f0-9]{24}$")
    variable: Variable | None=None
    qc: Literal["strict","delayed"]="strict"
    snapshot: str | None=None


class MetadataArgs(Contract):
    message: str=Field(min_length=1,max_length=1500)
    snapshot: str=Field(max_length=80)


def get_catalog():
    return catalog(db)


def find_profiles(filters: Filters):
    result,_=analyze(db,filters)
    return {k:result[k] for k in ("filters","snapshot","counts","warnings","units","groups")}


def get_evidence(filters: Filters, bin: int, group: int, offset: int=0, limit: int=20):
    args=EvidenceArgs(filters=filters,bin=bin,group=group,offset=offset,limit=limit)
    if group>=len(filters.periods):
        raise ValueError("Group is outside the analysis.")
    result,rows=analyze(db,filters)
    contributors={}
    for row in rows:
        if row["bin"]==args.bin and args.group in row["groups"]:
            uid=row["profile_id"]
            item=contributors.setdefault(uid,{"id":uid,"wmo":row["wmo"],"time":row["time"],
                                               "source":row["source_file"],"rows":0})
            item["rows"]+=1
    return {"contributors":list(contributors.values())[args.offset:args.offset+args.limit],
            "total":len(contributors),"snapshot":result["snapshot"]["revision"]}


def nearest_floats(point: Position, cutoff: date, snapshot: str | None=None):
    args=LocateArgs(point=point,cutoff=cutoff,snapshot=snapshot)
    return nearest(db,args.point,args.cutoff,args.snapshot)


def get_profile(profile_id: str, variable: Variable | None=None,
                qc: Literal["strict","delayed"]="strict",snapshot: str | None=None):
    args=ProfileArgs(profile_id=profile_id,variable=variable,qc=qc,snapshot=snapshot)
    item=profile(db,args.profile_id,args.variable,args.qc,args.snapshot)
    item["reading_count"]=len(item.pop("rows"))
    return item


def search_metadata(message: str,snapshot: str):
    args=MetadataArgs(message=message,snapshot=snapshot)
    docs,mode=retrieve(args.message,args.snapshot)
    return {"documents":docs,"mode":mode}


TOOLS={
    "get_catalog":(get_catalog,Contract),
    "find_profiles":(find_profiles,SearchArgs),
    "compare_profiles":(find_profiles,SearchArgs),
    "depth_time":(find_profiles,SearchArgs),
    "nearest_floats":(nearest_floats,LocateArgs),
    "get_profile":(get_profile,ProfileArgs),
    "get_evidence":(get_evidence,EvidenceArgs),
    "search_metadata":(search_metadata,MetadataArgs),
}


def offline():
    for line in sys.stdin:
        request={}
        try:
            request=json.loads(line)
            method=request.get("method")
            if "id" not in request:
                continue
            params=request.get("params",{})
            if method=="initialize":
                result={"protocolVersion":"2025-06-18","capabilities":{"tools":{}},
                        "serverInfo":{"name":"floatchat-ocean","version":"1.0.0"}}
            elif method=="tools/list":
                result={"tools":[{"name":n,"inputSchema":schema.model_json_schema()}
                                 for n,(_,schema) in TOOLS.items()]}
            elif method=="tools/call":
                function,schema=TOOLS[params["name"]]
                args=schema.model_validate(params.get("arguments",{}))
                payload=function(**{k:getattr(args,k) for k in type(args).model_fields})
                result={"structuredContent":payload,"content":[{"type":"text","text":json.dumps(payload)}]}
            elif method=="ping":
                result={}
            else:
                raise ValueError("Unknown MCP method")
            envelope={"result":result}
        except (ValueError,KeyError,TypeError) as e:
            envelope={"error":{"code":-32602,"message":str(e)}}
        print(json.dumps({"jsonrpc":"2.0","id":request.get("id"),**envelope}),flush=True)


if __name__=="__main__":
    remote=os.getenv("MCP_LISTEN")=="1"
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as error:
        if remote:
            raise SystemExit("MCP HTTP mode requires the integration dependencies.") from error
        offline()
    else:
        server=FastMCP("floatchat-ocean",host="0.0.0.0" if remote else "127.0.0.1",port=8090)
        for name,(fn,_) in TOOLS.items():
            server.tool(name=name)(fn)
        server.run(transport="streamable-http" if remote else "stdio")
