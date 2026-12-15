"""Local administrator check. Never print identifiers of users or provider settings."""
import json
import os
from pathlib import Path
from sqlalchemy import func,select
from sqlalchemy.exc import SQLAlchemyError
from db.store import SnapshotMissing,engine,snapshot
from db.watch import alerts,rules,screens


def main():
    try:
        with engine(write=True).connect() as con:
            m=snapshot(con)
            counts=con.execute(select(screens.c.parameter,func.count()).where(
                screens.c.revision==m["revision"]).group_by(screens.c.parameter))
            status=dict(revision=m["revision"],indexed=m["published"],latest=m["dates"][1],
                        profiles=m["profiles"],floats=m["floats"],measurements=m["measurements"],
                        screened_profiles=dict(counts.all()),
                        rules=con.scalar(select(func.count()).select_from(rules)),
                        delivery=dict(con.execute(select(alerts.c.delivery,func.count()).group_by(alerts.c.delivery)).all()))
    except (SQLAlchemyError,SnapshotMissing):
        raise SystemExit("No healthy archive. Check database access, migrations and snapshot.")
    try:
        sync=json.loads((Path(os.getenv("DATA_DIR","data"))/"sync-status.json").read_text())
        status["sync"]={k:sync.get(k) for k in ("state","started","checked","last_success","revision")}
    except (OSError,ValueError,AttributeError):
        status["sync"]={"state":"unreported"}
    print(json.dumps(status,indent=2))
    if not status["screened_profiles"] or status["sync"]["state"]=="failed":
        raise SystemExit(1)


if __name__=="__main__":
    main()
