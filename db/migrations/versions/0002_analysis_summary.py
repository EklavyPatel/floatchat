from alembic import op
import sqlalchemy as sa

revision="0002"
down_revision="0001"


def upgrade():
    op.add_column("analyses",sa.Column("method",sa.String(30)))
    op.add_column("analyses",sa.Column("summary",sa.JSON()))
    op.create_index("analysis_expiry","analyses",["expires"])
    op.create_index("analysis_owner","analyses",["owner"])
    if op.get_bind().dialect.name=="postgresql":
        op.execute("""
            DO $role$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'floats_session') THEN
                    GRANT SELECT, INSERT, DELETE ON analyses TO floats_session;
                END IF;
            END $role$
        """)


def downgrade():
    op.drop_index("analysis_owner",table_name="analyses")
    op.drop_index("analysis_expiry",table_name="analyses")
    op.drop_column("analyses","summary")
    op.drop_column("analyses","method")
