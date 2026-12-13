from unittest.mock import Mock

import pytest

from db import store
from pipelines.argo import cloud, pipeline as p


def test_cloud_round_trip(tmp_path, monkeypatch):
    def database(name):
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/{name}.db")
        store.metadata.create_all(store.engine())
    database("writer")
    path, source = p.local_sources(p.ARCHIVE)[0]
    source.pop("archive")
    source.update(path="dac/coriolis/1900857/profiles/D1900857_001.nc", index_update="20200101", update="")
    cached = tmp_path / "cache" / p.cache_key(source) / "D1900857_001.nc"
    cached.parent.mkdir(parents=True)
    cached.write_bytes(path.read_bytes())
    current = p.ingest([(cached, source)], root=tmp_path, strict=True)
    storage = Mock()
    storage.upload.side_effect = OSError()
    with pytest.raises(OSError):
        cloud.publish(tmp_path, current, None, storage)
    storage.activate.assert_not_called()
    storage.upload.side_effect = None
    cloud.publish(tmp_path, current, None, storage)
    storage.activate.assert_called_once_with(current)
    key, uploaded = storage.upload.call_args.args
    database("reader")
    storage.download.return_value = uploaded
    assert cloud.restore(tmp_path/"reader", current, storage)["revision"] == current["revision"]
    assert storage.download.call_args.args[0] == key
    storage.download.return_value = bytes(source["bytes"])
    with pytest.raises(ValueError, match="checksum"):
        cloud.restore(tmp_path/"broken", current, storage)
    current["sources"][0]["path"] = "dac/../../bad.nc"
    with pytest.raises(ValueError, match="profile path"):
        cloud.restore(tmp_path, current, storage)


def test_supabase_private_storage_and_catalog():
    import httpx
    from pipelines.argo.supabase import Archive

    key = 'argo/' + 'a'*64 + '.nc'
    def respond(request):
        path = request.url.path
        if path == '/auth/v1/token':
            assert request.url.params['grant_type'] == 'password'
            return httpx.Response(200, json={'access_token': 'session'})
        assert request.headers['Authorization'] == 'Bearer session'
        if path == '/rest/v1/floatchat_archive':
            if request.method == 'PATCH':
                return httpx.Response(200, json=[{'id': 1, 'manifest': {'revision': 'test'}}])
            return httpx.Response(200, json=[{'manifest': None}])
        if path == '/storage/v1/object/floatchat-argo/' + key:
            assert request.method == 'POST'
            return httpx.Response(409)
        assert path == '/storage/v1/object/authenticated/floatchat-argo/' + key
        return httpx.Response(200, content=b'abc')

    with httpx.Client(base_url='https://example.org', transport=httpx.MockTransport(respond)) as client:
        archive = Archive(client)
        archive.login('reader@example.org', 'test')
        assert archive.active() is None
        archive.upload(key, b'abc')
        with pytest.raises(ValueError, match='differs'):
            archive.upload(key, b'xyz')
        with pytest.raises(ValueError, match='exceeds'):
            archive.download(key, 2)
        archive.activate({'revision': 'test'})


def test_workflow_exchanges_identity_without_forwarding_github_credentials(monkeypatch):
    import httpx
    from pipelines.argo.supabase import Archive

    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://example.org/token?api-version=2")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-credential")

    def respond(request):
        if request.url.host == "example.org":
            assert request.url.params["audience"] == "https://storage.example.org/functions/v1/floatchat-session"
            assert request.headers["authorization"] == "Bearer request-credential"
            return httpx.Response(200, json={"value": "workflow-identity"})
        assert request.url.host == "storage.example.org"
        assert request.headers["authorization"] == "Bearer workflow-identity"
        return httpx.Response(200, json={"access_token": "writer"})

    with httpx.Client(base_url="https://storage.example.org", transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(httpx, "get", client.get)
        Archive(client).workflow_login()
        assert client.headers["authorization"] == "Bearer writer"
