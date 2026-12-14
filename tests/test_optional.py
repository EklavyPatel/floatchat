import asyncio
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from db.store import engine
from packages.ocean.contracts import Filters
from packages.ocean.query import analyze,catalog
from pipelines.argo.fixture import create_fixture
from pipelines.argo.pipeline import ingest,local_sources


@pytest.mark.postgis
def test_postgis(tmp_path,monkeypatch):
    url=os.getenv("FLOATCHAT_TEST_POSTGIS_URL")
    if not url:
        pytest.skip("Set FLOATCHAT_TEST_POSTGIS_URL to a disposable database")
    monkeypatch.setenv("DATABASE_URL",url)
    monkeypatch.setenv("INGEST_DATABASE_URL",url)
    command.upgrade(Config("alembic.ini"),"head")
    db=engine(url=url)
    create_fixture(tmp_path)
    ingest(local_sources(tmp_path),True,tmp_path,True)
    with db.connect() as con:
        pos=con.execute(text("SELECT ST_X(position), ST_Y(position), lon, lat FROM profiles LIMIT 1")).first()
        assert pos[0]==pos[2] and pos[1]==pos[3]
    filters=Filters.model_validate(catalog(db)["default"])
    r,_=analyze(db,filters)
    assert r["counts"]["rows"]>0


@pytest.mark.live
def test_live_provider():
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")):
        pytest.skip("Set GEMINI_API_KEY or OPENAI_API_KEY to run a live provider request")
    from apps.api.conversation import provider_plan
    from datetime import date

    description=catalog(engine())
    plan=asyncio.run(provider_plan("Compare February and July 2019 temperature in the Arabian Sea to 500 m",
                                    None,description,[],date.today()))
    assert plan.action=="compare_periods"
    assert plan.variables==["TEMP"] and plan.depth_max==500
