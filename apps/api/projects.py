"""Capability-based workspaces for a trusted single service. Never persist raw keys."""
from hashlib import sha256
from time import time
import secrets
from typing import Literal

from fastapi import Request,HTTPException
from pydantic import Field
from sqlalchemy import select,delete,func

from apps.api.monitor import actor
from apps.api.accounts import uses_cloud, workspace
from packages.ocean.contracts import Contract
from db.watch import projects,members,items,screens
from packages.ocean.contracts import Variable


class NewProject(Contract):
    title:str=Field(min_length=1,max_length=96)


class Bookmark(Contract):
    revision:str=Field(pattern="^argo-[a-f0-9]{12}$")
    parameter:Variable
    profile:str=Field(pattern="^[0-9a-f]{24}$")
    low:int=Field(ge=0,multiple_of=25)
    high:int=Field(le=12000,multiple_of=25)


class Entry(Contract):
    note:str=Field(default="",max_length=3000)
    conversation:str=Field(default="",max_length=8000)
    analysis_id:str|None=Field(None,max_length=40)
    view:str=Field(default="compare",max_length=32)
    bookmark:Bookmark|None=None


class Join(Contract):
    token:str=Field(pattern="^[a-f0-9]{64}$")


def access(con,who,pid,level="viewer"):
    owner=con.scalar(select(projects.c.owner).where(projects.c.id==pid))
    role="owner" if owner==who else con.scalar(select(members.c.role).where(
        members.c.project==pid,members.c.member==who,members.c.expires>time()))
    if not owner or not role or {"owner":3,"editor":2,"viewer":1}[role]<{"owner":3,"editor":2,"viewer":1}[level]:
        raise HTTPException(404,"Workspace unavailable.")
    return role


def register(app,db,session,analyses):
    @app.get("/api/v1/projects")
    def listing(request:Request):
        if uses_cloud(request):
            return workspace(request,"projects")
        who=actor(request)
        shared=select(members.c.project).where(members.c.member==who,members.c.expires>time())
        with session.connect() as con:
            return [dict(id=r.id,title=r.data["title"]) for r in con.execute(
                select(projects).where((projects.c.owner==who)|projects.c.id.in_(shared)))]

    @app.post("/api/v1/projects")
    def create(request:Request,body:NewProject):
        analyses.rate(request.state.owner)
        if uses_cloud(request):
            return workspace(request,"create",title=body.title)
        who=actor(request)
        uid=secrets.token_hex(16)
        with session.begin() as con:
            if con.scalar(select(func.count()).select_from(projects).where(projects.c.owner==who))>=20:
                raise HTTPException(429,"Workspace limit reached.")
            con.execute(projects.insert().values(id=uid,owner=who,data=body.model_dump()))
        return {"id":uid}

    @app.post("/api/v1/projects/join")
    def join(request:Request,body:Join):
        analyses.rate(request.state.owner)
        if uses_cloud(request):
            return workspace(request,"join",token=body.token)
        who=actor(request)
        hashed="invite-"+sha256(body.token.encode()).hexdigest()
        with session.begin() as con:
            invite=con.execute(delete(members).where(members.c.member==hashed,members.c.expires>time())
                               .returning(members.c.project,members.c.role)).first()
            if not invite:
                raise HTTPException(404,"Invitation invalid or expired.")
            con.execute(delete(members).where(members.c.project==invite.project,members.c.member==who))
            con.execute(members.insert().values(project=invite.project,member=who,role=invite.role,
                                               expires=time()+30*86400))
        return {"id":invite.project}

    @app.post("/api/v1/projects/{pid}/invite")
    def invite(request:Request,pid:str,role:Literal["editor","viewer"]):
        analyses.rate(request.state.owner)
        if uses_cloud(request):
            return workspace(request,"invite",id=pid,role=role)
        with session.begin() as con:
            access(con,actor(request),pid,"owner")
            token=secrets.token_hex(32)
            con.execute(members.insert().values(project=pid,member="invite-"+sha256(token.encode()).hexdigest(),
                                                role=role,expires=time()+86400))
        return dict(token=token)

    @app.delete("/api/v1/projects/{pid}/members")
    def revoke(request:Request,pid:str):
        if uses_cloud(request):
            return workspace(request,"revoke",id=pid)
        with session.begin() as con:
            access(con,actor(request),pid,"owner")
            con.execute(delete(members).where(members.c.project==pid))
        return {"revoked":True}

    @app.get("/api/v1/projects/{pid}")
    def detail(request:Request,pid:str):
        if uses_cloud(request):
            return workspace(request,"detail",id=pid)
        with session.connect() as con:
            role=access(con,actor(request),pid)
            return dict(role=role,title=con.scalar(select(projects.c.data).where(projects.c.id==pid))["title"],
                entries=[dict(id=r.id,created=r.created,**r.data) for r in con.execute(
                    select(items).where(items.c.project==pid).order_by(items.c.created.desc()))])

    @app.post("/api/v1/projects/{pid}")
    def add(request:Request,pid:str,entry:Entry):
        analyses.rate(request.state.owner)
        payload=entry.model_dump(exclude={"analysis_id"})
        if entry.bookmark is not None:
            b=entry.bookmark
            with db.connect() as con:
                record=con.scalar(select(screens.c.data).where(screens.c.revision==b.revision,
                                  screens.c.profile==b.profile,screens.c.parameter==b.parameter))
            if not record or not any(x["low"]==b.low and x["high"]==b.high for x in record["bands"]):
                raise ValueError("Invalid bookmark")
        if entry.analysis_id:
            a,_=analyses.get(request.state.owner,entry.analysis_id,db)
            payload.update(recipe=a["filters"],revision=a["snapshot"]["revision"],counts=a["counts"],doi=a["doi"])
        if not (entry.analysis_id or entry.note or entry.bookmark):
            raise ValueError("Add a note or investigation.")
        if uses_cloud(request):
            return workspace(request,"add",id=pid,data=payload)
        who=actor(request)
        with session.begin() as con:
            access(con,who,pid,"editor")
            if con.scalar(select(func.count()).select_from(items).where(items.c.project==pid))>=100:
                raise HTTPException(429,"Project entry limit reached.")
            con.execute(items.insert().values(id=secrets.token_hex(16),project=pid,created=time(),data=payload))
        return {"saved":True}

    @app.delete("/api/v1/projects/{pid}")
    def remove(request:Request,pid:str):
        analyses.rate(request.state.owner)
        if uses_cloud(request):
            return workspace(request,"delete_project",id=pid)
        with session.begin() as con:
            access(con,actor(request),pid,"owner")
            con.execute(delete(items).where(items.c.project==pid))
            con.execute(delete(members).where(members.c.project==pid))
            con.execute(delete(projects).where(projects.c.id==pid))
        return {"removed":True}
