import io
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
    storage, catalog = Mock(), Mock()
    storage.put_object.side_effect = OSError()
    with pytest.raises(OSError):
        cloud.publish(tmp_path, current, None, storage, "bucket", catalog)
    catalog.execute.assert_not_called()
    storage.put_object.side_effect = None
    cloud.publish(tmp_path, current, None, storage, "bucket", catalog)
    catalog.commit.assert_called_once()
    uploaded = storage.put_object.call_args.kwargs
    database("reader")
    storage.get_object.return_value = {"Body": io.BytesIO(uploaded["Body"])}
    assert cloud.restore(tmp_path/"reader", current, storage, "bucket")["revision"] == current["revision"]
    assert storage.get_object.call_args.kwargs["Key"] == uploaded["Key"]
    storage.get_object.return_value = {"Body": io.BytesIO(bytes(source["bytes"]))}
    with pytest.raises(ValueError, match="checksum"):
        cloud.restore(tmp_path/"broken", current, storage, "bucket")
    current["sources"][0]["path"] = "dac/../../bad.nc"
    with pytest.raises(ValueError, match="profile path"):
        cloud.restore(tmp_path, current, storage, "bucket")
