from alembic import op
import sqlalchemy as sa
from db.store import analyses, metadata, registry
from packages.ocean.contracts import VARIABLES

revision = "0001"
down_revision = None


def upgrade():
    connection = op.get_bind()
    if connection.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    metadata.create_all(connection, tables=[t for t in metadata.sorted_tables if t is not analyses])
    op.create_table("analyses",
        sa.Column("id",sa.String(40),primary_key=True),
        sa.Column("owner",sa.String(80),nullable=False),
        sa.Column("revision",sa.String(80),sa.ForeignKey("snapshots.revision"),nullable=False),
        sa.Column("filters",sa.JSON(),nullable=False),
        sa.Column("expires",sa.Float(),nullable=False))
    if connection.dialect.name == "postgresql":
        op.execute("ALTER TABLE profiles ADD COLUMN position geometry(Point,4326) "
                   "GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lon,lat),4326)) STORED")
        op.execute("CREATE INDEX profile_position_gist ON profiles USING GIST(position)")
    op.bulk_insert(registry, [{"name": key, "record": val} for key,val in VARIABLES.items()])


def downgrade():
    metadata.drop_all(op.get_bind())
