"""Optional account storage. PostgREST verifies the JWT and the RPC checks auth.uid()."""
import os
import re
from hashlib import sha256
from uuid import UUID
from typing import Literal

import httpx
from fastapi import HTTPException, Request
from pydantic import Field, model_validator

from packages.ocean.contracts import Contract, REGIONS, Variable


def configuration():
    ref=os.getenv("SUPABASE_PROJECT_REF","")
    key=os.getenv("SUPABASE_PUBLISHABLE_KEY","")
    if not re.fullmatch("[a-z0-9]{20}",ref) or not re.fullmatch(r"sb_publishable_[\w-]+",key):
        return {}
    return dict(url=f"https://{ref}.supabase.co",key=key)


class Preferences(Contract):
    name: str = Field(default="", max_length=60)
    language: Literal["en-IN", "hi-IN", "gu-IN", "ta-IN"] = "en-IN"
    region: str = ""
    parameter: Variable = "TEMP"

    @model_validator(mode="after")
    def supported(self):
        if self.parameter == "PRES" or (self.region and self.region not in REGIONS):
            raise ValueError("Choose an OceanWatch region and measurement.")
        return self


def uses_cloud(request):
    # Only an explicit pre-migration session may select the old temporary collection.
    return "authorization" in request.headers and request.query_params.get("storage") != "temporary"


def verified_user(authorization):
    config=configuration()
    if not config or not re.fullmatch(r"Bearer [\w.-]{32,4096}",authorization,re.ASCII):
        raise HTTPException(401,"Sign in again.")
    try:
        response=httpx.get(config["url"]+"/auth/v1/user",timeout=5,
                           headers={"apikey":config["key"],"Authorization":authorization})
        if response.status_code in (401,403):
            raise HTTPException(401,"Sign in again.")
        response.raise_for_status()
        user=response.json()
        if not user.get("email_confirmed_at") or user.get("is_anonymous"):
            raise HTTPException(403,"Confirm your email before signing in.")
        uid=UUID(user["id"])
    except (httpx.HTTPError,ValueError,KeyError,TypeError,AttributeError):
        raise HTTPException(503,"Account verification unavailable.") from None
    return sha256(f'{config["url"]}/users/{uid}'.encode()).hexdigest()


def workspace(request, op, **payload):
    config = configuration()
    token = request.headers.get("authorization", "")
    if not config or not re.fullmatch(r"Bearer [\w.-]{32,4096}", token, re.ASCII):
        raise HTTPException(401, "Sign in to your account first.")
    try:
        response = httpx.post(config["url"] + "/rest/v1/rpc/floatchat_workspace",
                              headers={"apikey": config["key"], "Authorization": token},
                              json={"op": op, "payload": payload}, timeout=8)
        if response.status_code in (401, 403):
            raise HTTPException(401, "Confirm your email or sign in again from Projects.")
        if response.status_code == 400:
            raise HTTPException(422, "Check the workspace details and try again.")
        if response.status_code == 409:
            raise HTTPException(422, "Check the length and content of your entry.")
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, list if op == "projects" else dict):
            raise ValueError()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Account storage unavailable. Check your account before retrying.") from None
    if result == {"error":"missing"}:
        raise HTTPException(404, "Item unavailable or invitation expired.")
    if result == {"error":"limit"}:
        raise HTTPException(429, "Account limit reached. Remove an item before adding another.")
    return result


def register(app, analyses):
    @app.get("/api/v1/account")
    def account():
        config = configuration()
        if not config:
            return {}
        try:
            response = httpx.post(config["url"] + "/rest/v1/rpc/floatchat_workspace_ready",
                                  headers={"apikey": config["key"]}, json={}, timeout=3)
            if response.status_code == 404 and response.json().get("code") == "PGRST202":
                return dict(config, ready=False, temporary=True)
            ready = response.is_success and response.json() == 1
        except (httpx.HTTPError, ValueError, AttributeError):
            ready = False
        return dict(config, ready=ready)

    @app.get("/api/v1/preferences")
    def preferences(request: Request):
        return Preferences.model_validate(workspace(request, "preferences"))

    @app.post("/api/v1/preferences")
    def save(request: Request, body: Preferences):
        analyses.rate(request.state.owner)
        return workspace(request, "save_preferences", data=body.model_dump())
