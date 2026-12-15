import os
from pathlib import Path

from sqlalchemy import (Boolean, CheckConstraint, Column, Float, ForeignKey, ForeignKeyConstraint,
                        Index, Integer, JSON, MetaData, String, Table, create_engine, event,
                        insert, select, text, update)

metadata = MetaData()
snapshots = Table("snapshots", metadata,
    Column("revision", String(80), primary_key=True), Column("active", Boolean, nullable=False),
    Column("fixture", Boolean, nullable=False), Column("manifest", JSON, nullable=False))
sources = Table("source_files", metadata,
    Column("revision", ForeignKey("snapshots.revision"), primary_key=True),
    Column("path", String(350), primary_key=True), Column("record", JSON, nullable=False))
floats = Table("floats", metadata, Column("wmo", String(8), primary_key=True))
profiles = Table("profiles", metadata,
    Column("revision", ForeignKey("snapshots.revision"), primary_key=True),
    Column("id", String(24), primary_key=True), Column("wmo", ForeignKey("floats.wmo"), nullable=False),
    Column("time", String(32), nullable=False), Column("lat", Float, nullable=False),
    Column("lon", Float, nullable=False), Column("source", String(350), nullable=False),
    Column("record", JSON, nullable=False),
    ForeignKeyConstraint(["revision", "source"], ["source_files.revision", "source_files.path"]),
    CheckConstraint("lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180"))
Index("profile_time", profiles.c.revision, profiles.c.time)
Index("profile_track", profiles.c.revision, profiles.c.wmo, profiles.c.time)
levels = Table("levels", metadata,
    Column("revision", String(80), primary_key=True), Column("profile", String(24), primary_key=True),
    Column("level", Integer, primary_key=True), CheckConstraint("level >= 0"),
    ForeignKeyConstraint(["revision", "profile"], ["profiles.revision", "profiles.id"]))
measurements = Table("measurements", metadata,
    Column("revision", String(80), primary_key=True), Column("profile", String(24), primary_key=True),
    Column("level", Integer, primary_key=True), Column("variable", String(32), primary_key=True),
    Column("record", JSON, nullable=False),
    ForeignKeyConstraint(["revision","profile","level"],["levels.revision","levels.profile","levels.level"]))
Index("measurements_variable", measurements.c.revision, measurements.c.variable, measurements.c.profile)
registry = Table("variable_registry", metadata,
    Column("name", String(32), primary_key=True), Column("record", JSON, nullable=False))
retrieval = Table("retrieval_records", metadata,
    Column("revision", ForeignKey("snapshots.revision"), primary_key=True),
    Column("id", String(100), primary_key=True), Column("record", JSON, nullable=False))
analyses = Table("analyses", metadata,
    Column("id", String(40), primary_key=True), Column("owner", String(80), nullable=False),
    Column("revision", ForeignKey("snapshots.revision"), nullable=False),
    Column("filters", JSON, nullable=False), Column("expires", Float, nullable=False),
    Column("method", String(30)), Column("summary", JSON))
Index("analysis_expiry", analyses.c.expires)
Index("analysis_owner", analyses.c.owner)


def database_url(write=False):
    return (os.getenv("INGEST_DATABASE_URL" if write else "READ_DATABASE_URL")
            or os.getenv("DATABASE_URL", "sqlite:///data/floatchat.db"))


def engine(write=False, url=None):
    url = url or database_url(write)
    if url.startswith("sqlite:///") and ":memory:" not in url:
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    db = create_engine(url, pool_pre_ping=True)
    if db.dialect.name == "sqlite":
        @event.listens_for(db, "connect")
        def foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
    return db


def publish(db, manifest, dataset, *, replace_active=True, expected_revision=None):
    revision = manifest["revision"]
    with db.begin() as con:
        if db.dialect.name == "postgresql":
            con.exec_driver_sql("SELECT pg_advisory_xact_lock(25040)")
        elif db.dialect.name == "sqlite":
            con.exec_driver_sql("BEGIN IMMEDIATE")
        exists = con.scalar(select(snapshots.c.revision).where(snapshots.c.revision == revision))
        old = con.scalar(select(snapshots.c.manifest).where(snapshots.c.active, snapshots.c.fixture == manifest["fixture"]))
        if expected_revision and (old or {}).get("revision") != expected_revision:
            raise ValueError("Active revision changed during sync. Retry with the new archive.")
        if not exists:
            con.execute(insert(snapshots), dict(revision=revision, active=False, fixture=manifest["fixture"], manifest=manifest))
            con.execute(insert(sources), [dict(revision=revision, path=s["path"], record=s) for s in manifest["sources"]])
            existing_floats = set(con.scalars(select(floats.c.wmo)))
            new_floats = sorted({p["wmo"] for p in dataset} - existing_floats)
            if new_floats:
                con.execute(insert(floats), [{"wmo": wmo} for wmo in new_floats])
            for p in dataset:
                obs = p["observations"]
                con.execute(insert(profiles), dict(revision=revision, id=p["id"], wmo=p["wmo"],
                            time=p["time"], lat=p["lat"], lon=p["lon"], source=p["source_file"],
                            record={key: value for key, value in p.items() if key != "observations"}))
                con.execute(insert(levels), [dict(revision=revision, profile=p["id"], level=i)
                            for i in sorted({o["level"] for o in obs})])
                con.execute(insert(measurements), [dict(revision=revision, profile=p["id"],
                            level=o["level"], variable=o["variable"], record=o) for o in obs])
            from packages.ocean.watch import publish_watch
            publish_watch(con,manifest,dataset,old)
        elif not manifest["fixture"]:
            # Populate screening tables once following an upgrade of a populated database.
            from db.watch import screens
            if not con.scalar(select(screens.c.profile).where(screens.c.revision==revision).limit(1)):
                from packages.ocean.watch import publish_watch
                saved=con.scalar(select(snapshots.c.manifest).where(snapshots.c.revision==revision))
                publish_watch(con,saved,dataset,None)
        # Fixtures and bootstrap imports must preserve a concurrently published real revision.
        active_real = con.scalar(select(snapshots.c.revision).where(snapshots.c.active, ~snapshots.c.fixture))
        if not active_real or (replace_active and not manifest["fixture"]):
            con.execute(update(snapshots).where(snapshots.c.active).values(active=False))
            con.execute(update(snapshots).where(snapshots.c.revision == revision).values(active=True))
    previous = (old or {}).get("record_hashes", {})
    current = manifest["record_hashes"]
    return {"imported": sum(k not in previous for k in current), "updated": sum(
        k in previous and previous[k] != v for k,v in current.items()),
        "unchanged": sum(previous.get(k) == v for k,v in current.items())}


class SnapshotMissing(ValueError):
    pass


def snapshot(con, revision=None):
    condition = snapshots.c.revision == revision if revision else snapshots.c.active
    row = con.execute(select(snapshots.c.manifest).where(condition)).scalar_one_or_none()
    if not row:
        raise SnapshotMissing("This snapshot revision is unavailable. Import its manifest or use the active revision.")
    return row


def records(con, revision, *, start=None, end=None, wmo=None, ids=None, bounds=None):
    query = select(profiles.c.record).where(profiles.c.revision == revision)
    if start is not None:
        query = query.where(profiles.c.time >= start)
    if end is not None:
        query = query.where(profiles.c.time < end)
    if wmo:
        query = query.where(profiles.c.wmo == wmo)
    if ids:
        query = query.where(profiles.c.id.in_(ids))
    if bounds:
        west,south,east,north = bounds
        if con.dialect.name=="postgresql":
            envelope=text("position && ST_MakeEnvelope(:west,:south,:east,:north,4326)").bindparams(
                west=west,south=south,east=east,north=north)
            query=query.where(envelope)
        else:
            query=query.where(profiles.c.lon.between(west,east), profiles.c.lat.between(south,north))
    return list(con.scalars(query.order_by(profiles.c.time, profiles.c.id)))


def readings(con, revision, ids, variable=None):
    for offset in range(0, len(ids), 400):
        query = select(measurements.c.profile, measurements.c.record).where(
            measurements.c.revision == revision, measurements.c.profile.in_(ids[offset:offset+400]))
        if variable:
            query = query.where(measurements.c.variable == variable)
        yield from con.execute(query.order_by(measurements.c.profile, measurements.c.level))

# Register app tables for isolated metadata.create_all test databases too.
from db import watch as watch_tables
