"""User identity is verified by Supabase Auth. The app never receives passwords."""
import os
import re
from hashlib import sha256
from uuid import UUID

import httpx
from fastapi import HTTPException


def configuration():
    ref=os.getenv("SUPABASE_PROJECT_REF","")
    key=os.getenv("SUPABASE_PUBLISHABLE_KEY","")
    if not re.fullmatch("[a-z0-9]{20}",ref) or not re.fullmatch(r"sb_publishable_[\w-]+",key):
        return {}
    return dict(url=f"https://{ref}.supabase.co",key=key)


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
