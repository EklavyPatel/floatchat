"""Gemini access is server-side. Never include provider text or keys in diagnostics."""
import asyncio
from collections import deque
import json
import logging
import os
import re
from threading import Lock
from time import monotonic

log = logging.getLogger(__name__)
_calls = deque()
_guard = Lock()
_pause_until = 0.0


def provider():
    if os.getenv("GEMINI_API_KEY"):
        return "Gemini"
    return "OpenAI" if os.getenv("OPENAI_API_KEY") else "limited"


def model():
    name = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    if not re.fullmatch(r"gemini-[a-z0-9.-]{1,64}", name):
        raise ValueError("Invalid model name")
    return name


class Unavailable(Exception):
    pass


def reserve():
    now = monotonic()
    with _guard:
        while _calls and _calls[0] <= now-60:
            _calls.popleft()
        if now < _pause_until or len(_calls) >= 12:
            raise Unavailable("rate limit")
        _calls.append(now)


async def generate(schema, instruction, payload, image=None):
    global _pause_until
    reserve()
    try:
        from google import genai
        from google.genai import types

        parts = [types.Part.from_text(text=json.dumps(payload, ensure_ascii=False))]
        if image:
            parts.append(types.Part.from_bytes(data=image, mime_type="image/png"))
        opts = types.HttpOptions(timeout=12000, retry_options=types.HttpRetryOptions(attempts=1))
        config = types.GenerateContentConfig(system_instruction=instruction, temperature=0,
                    max_output_tokens=1100, response_mime_type="application/json",
                    response_json_schema=schema.model_json_schema())
        async with genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=opts).aio as client:
            answer = await asyncio.wait_for(client.models.generate_content(
                model=model(), contents=parts, config=config), 13)
        return schema.model_validate_json(answer.text or "")
    except Exception as exc:
        code = getattr(exc,"code",None)
        reason = {400:"invalid request",401:"authorization",403:"access denied",
                  404:"model unavailable",429:"rate limit",503:"busy"}.get(code,"unavailable")
        if code == 429:
            _pause_until = monotonic()+60
        log.warning("gemini_fallback type=%s reason=%s", type(exc).__name__, reason)
        raise Unavailable(reason) from None
