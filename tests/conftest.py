
from alembic import command
from alembic.config import Config
import anyio.to_thread
import pytest
from httpx import ASGITransport, AsyncClient

from db.store import engine
from pipelines.argo.fixture import create_fixture
from pipelines.argo.pipeline import ARCHIVE, ingest, local_sources


@pytest.fixture(scope="session")
def databases(tmp_path_factory):
    from pytest import MonkeyPatch

    patch=MonkeyPatch()
    mappings={}
    for kind in ("fixture","argo"):
        root=tmp_path_factory.mktemp(kind)
        url=f"sqlite:///{root}/fresh.db"
        patch.setenv("DATABASE_URL",url)
        command.upgrade(Config("alembic.ini"),"head")
        path=root/"fixtures" if kind=="fixture" else ARCHIVE
        if kind=="fixture":
            create_fixture(path)
        manifest=ingest(local_sources(path),fixture=kind=="fixture",root=root,strict=True)
        mappings[kind]=(engine(url=url),manifest,path,root,url)
    patch.undo()
    yield mappings
    for db,*_ in mappings.values():
        db.dispose()


@pytest.fixture
def restricted_wakeup(monkeypatch):
    """In a no-network process, run ASGI worker callbacks inline when socket wakeups are denied."""
    import socket
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1",0))
    except PermissionError:
        async def inline(fn,*args,**kwargs):
            return fn(*args)

        monkeypatch.setattr(anyio.to_thread,"run_sync",inline)


@pytest.fixture
def client_factory(databases,monkeypatch,restricted_wakeup):
    def factory(kind="fixture",planner=None):
        from apps.api.main import create_app

        db,_,_,_,url=databases[kind]
        monkeypatch.setenv("DATABASE_URL",url)
        monkeypatch.delenv("READ_DATABASE_URL",raising=False)
        monkeypatch.delenv("OPENAI_API_KEY",raising=False)
        monkeypatch.delenv("GEMINI_API_KEY",raising=False)
        monkeypatch.delenv("APP_ORIGIN",raising=False)
        return AsyncClient(transport=ASGITransport(app=create_app(db,planner)),base_url="http://floatchat.test")
    return factory
