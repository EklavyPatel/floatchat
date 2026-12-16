"""Match account rules only after a verified publication. Use the existing writer session."""
from datetime import datetime, timedelta, timezone
from time import sleep

import httpx
from pydantic import ValidationError
from sqlalchemy import select

from db.watch import screens
from packages.ocean.watch import Rule


def rpc(client, op, **payload):
    for attempt in range(2):
        try:
            response = client.post("/rest/v1/rpc/floatchat_monitor",
                                   json={"op": op, "payload": payload}, timeout=8)
            return response.raise_for_status().json()
        except httpx.HTTPError as error:
            if attempt or (isinstance(error, httpx.HTTPStatusError)
                           and error.response.status_code < 500):
                raise
            sleep(1)


def dispatch(client, manifest, db, now=None):
    """Replay retained recent arrivals so an interrupted delivery can recover next sync."""
    if manifest["fixture"]:
        return 0
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=30)
    cursor = None
    stored = 0
    for _ in range(100):
        page = rpc(client, "page", after=cursor)
        active = {}
        for row in page:
            try:
                rule = Rule.model_validate(row["data"])
            except ValidationError:
                print("::warning::Skipped invalid monitoring rule.")
                continue
            if rule.paused or rule.channel != "in-app":
                continue
            active[row["id"]] = (rule, datetime.fromisoformat(row["changed"]), row["version"])
        # Newest matching profile only. Keep the same result across retries.
        pending = dict(active)
        hits = {}
        if active:
            query = select(screens.c.data).where(
                screens.c.revision == manifest["revision"],
                screens.c.parameter.in_({r.parameter for r, _, _ in active.values()}),
                screens.c.received >= cutoff.date().isoformat()
            ).order_by(screens.c.received.desc(), screens.c.measured.desc(), screens.c.profile)
            with db.connect() as con:
                for record in con.scalars(query):
                    if not pending:
                        break
                    received = datetime.fromisoformat(record["received"])
                    measured = datetime.fromisoformat(record["measured"])
                    if not cutoff <= measured <= received <= now:
                        continue
                    for key, (rule, changed, version) in list(pending.items()):
                        if received <= changed or record["parameter"] != rule.parameter:
                            continue
                        bands = [b for b in record["bands"] if rule.matches(record, b)]
                        if bands:
                            best = max(bands, key=lambda b: abs(b[rule.metric] - rule.threshold))
                            compact = {k: v for k, v in best.items() if k not in ("contributors","floats")}
                            hits[key] = (version, dict(record, bands=[compact], matches=len(bands)))
                            del pending[key]
        for key, (version, event) in hits.items():
            stored += int(rpc(client, "deliver", id=key, version=version, event=event)["stored"])
        if len(page) < 100:
            return stored
        cursor = page[-1]["id"]
    raise RuntimeError("Monitoring page budget reached")


def after_publish(client, manifest):
    from db.store import engine
    try:
        db = engine(write=True)
        try:
            count = dispatch(client, manifest, db)
            print(f"Account notifications delivered: {count}")
        finally:
            db.dispose()
    except Exception as error:
        # Never dump HTTP payloads or allow an inbox outage to block the science release.
        print(f"::warning::Account monitoring unavailable ({type(error).__name__}). Check migration and writer access. Retrying next sync.")
