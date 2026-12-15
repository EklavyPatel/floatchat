from alembic import op
from sqlalchemy import Index, select
from db.store import profiles, registry
from db.watch import tables
from packages.ocean.contracts import VARIABLES

revision="0003"
down_revision="0002"


def upgrade():
    db=op.get_bind()
    if db.dialect.name=="postgresql":
        for t,k in (("measurements","variable"),("variable_registry","name")):
            op.execute(f"ALTER TABLE {t} ALTER COLUMN {k} TYPE VARCHAR(32)")
    known=set(db.scalars(select(registry.c.name)))
    for code,v in VARIABLES.items():
        if code not in known:
            db.execute(registry.insert().values(name=code,record=v))
    op.create_index("profile_spatial","profiles",["revision","lon","lat","time"])
    for table in tables:
        table.create(db,checkfirst=True)
        if db.dialect.name=="postgresql":
            op.execute(f"REVOKE ALL ON {table.name} FROM PUBLIC")
            op.execute(f"ALTER TABLE {table.name} ENABLE ROW LEVEL SECURITY")
    if db.dialect.name=="postgresql":
        service_roles(db)


def downgrade():
    raise RuntimeError("Archive research records and restore the pre-upgrade backup to roll back.")


def service_roles(db):
    """The API enforces identity. DB roles separate science, ingestion and trusted session access."""
    access={
        "floats_reader":{"ocean_screens":"SELECT"},
        "floats_session":{"watch_rules":"ALL","watch_alerts":"SELECT, UPDATE",
                          "research_projects":"ALL","research_members":"ALL","research_items":"ALL"},
        "floats_ingest":{"ocean_screens":"SELECT, INSERT","watch_rules":"SELECT",
                         "watch_alerts":"SELECT, INSERT, UPDATE"},
    }
    for role,grants in access.items():
        if not db.exec_driver_sql(f"SELECT 1 FROM pg_roles WHERE rolname='{role}'").scalar():
            continue
        for table in tables:
            name=table.name
            op.execute(f"REVOKE ALL ON {name} FROM {role}")
            if name not in grants:
                continue
            permissions=grants[name]
            if permissions=="ALL":
                permissions="SELECT, INSERT, UPDATE, DELETE"
            op.execute(f"GRANT {permissions} ON {name} TO {role}")
            op.execute(f"CREATE POLICY {role}_service ON {name} TO {role} USING (true) WITH CHECK (true)")
