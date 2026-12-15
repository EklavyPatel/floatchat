"""A bounded investigation reuses the validated MCP search and existing report pipeline."""
import asyncio
from fastapi import Request, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import Field

from apps.api.conversation import limited_plan, apply, unsafe_request
from apps.api.briefing import briefing
from packages.ocean.query import catalog, Filters
from packages.ocean.contracts import Contract,REGIONS
from services.mcp.client import call
from datetime import datetime,timezone


class Objective(Contract):
    objective:str=Field(min_length=3,max_length=500)
    context:Filters


def register(app,db,analyses,perform):
    @app.post("/api/v1/investigate")
    async def agent(request:Request,body:Objective):
        owner=request.state.owner
        analyses.rate(owner)
        q=body.objective.lower()
        if unsafe_request(q) or any(x in q for x in ("forecast","predict","cause","disaster")):
            raise ValueError("Only observational investigations are supported.")
        c=await run_in_threadpool(catalog,db)
        plan=limited_plan(q.replace("warming","temperature").replace("subsurface",""),
                          body.context,datetime.now(timezone.utc).date())
        if plan.action not in ("compare_periods","compare_areas","find_profiles","depth_time"):
            raise ValueError("Specify an observed variable and a supported area or select filters.")
        if body.context.snapshot!=c["snapshot"]["revision"]:
            raise ValueError("Refresh the selection before investigating.")
        queries=apply(plan,body.context,Filters(**c["default"]))
        if len(queries)!=1:
            raise ValueError("Investigate one parameter per run.")
        f=queries[0]
        if "subsurface" in q and plan.depth_min is None:
            if f.depth_max<=25:
                raise ValueError("Choose a depth range below 25 m.")
            f=f.model_copy(update={"depth_min":max(25,f.depth_min)})
        if plan.region:
            f=f.model_copy(update={"profile_ids":[],"point":None,"radius_km":None,"wmo":plan.wmo})
        if plan.region and plan.action!="compare_areas" and any(period.area for period in f.periods):
            raise ValueError("Select one region first or name both regions to compare.")
        if not f.area and not f.wmo and not f.profile_ids:
            raise ValueError("Choose a study area or float first.")
        try:
            async with asyncio.timeout(25):
                tool="compare_profiles" if len(f.periods)==2 else "find_profiles"
                try:
                    await call((tool,{"filters":f.model_dump(mode="json")}))
                    transport="MCP"
                except (ValueError,RuntimeError,TimeoutError,OSError,ImportError):
                    transport="local Python"
                if await request.is_disconnected():
                    raise HTTPException(408,"Investigation cancelled")
                result=await run_in_threadpool(perform,owner,f)
                if not result["counts"]["rows"] or len(result["units"])!=1:
                    raise ValueError("No comparable evidence. Choose another window.")
                summary,rows=analyses.get(owner,result["id"],db)
                brief=await run_in_threadpool(briefing,db,summary,rows)
                flagged=[b for b in brief["bands"] if b["status"]=="review"]
                eligible=sum(b["status"]!="insufficient" for b in brief["bands"])
                next_step=(f"Inspect {flagged[0]['low']:g}–{flagged[0]['high']:g} m and compare adjacent bands."
                    if flagged else "Find more earlier years before interpreting departures."
                    if not eligible else "Repeat the comparison with independent floats.")
                return dict(analysis=result,steps=["Validate objective and filters","Read catalog "+c["snapshot"]["revision"],
                    transport+" · "+tool,"Calculate profile-weighted values","Screen latest profile against earlier years"],
                    finding=brief["finding"],limitations=brief["caution"],eligible=eligible,
                    flags=len(flagged),suggestion=next_step)
        except TimeoutError:
            raise HTTPException(504,"Investigation timed out.")
