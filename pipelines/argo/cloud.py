"""Rebuild an ephemeral query database from private, checksum-addressed NetCDF files."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from . import pipeline as p, sync


def object_key(source):
    digest = source["sha256"]
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid source checksum")
    return f"argo/{digest}.nc"


def restore(root, manifest, storage, bucket):
    sources = manifest["sources"]
    if manifest.get("fixture") or not 1 <= len(sources) <= 400:
        raise ValueError("Invalid cloud snapshot")
    archived = {s["path"]: path for path, s in p.local_sources(p.ARCHIVE)}
    files = []
    remaining = 250_000_000
    for source in sources:
        name = source["path"]
        key = object_key(source)
        size = source["bytes"]
        if not 0 < size <= min(remaining, p.MAX_FILE):
            raise ValueError("Cloud source exceeds budget")
        remaining -= size
        if source.get("archive"):
            path = archived[name]
        else:
            if not name.startswith("dac/") or not p.INDEX_PATH.fullmatch(name[4:]):
                raise ValueError("Invalid cloud profile path")
            path = root / "cache" / p.cache_key(source) / Path(name).name
            path.parent.mkdir(exist_ok=True, parents=True)
            with storage.get_object(Bucket=bucket, Key=key)["Body"] as stream:
                data = stream.read(size + 1)
            if len(data) != size:
                raise ValueError("Cloud source size mismatch")
            path.write_bytes(data)
        if path.stat().st_size != size or p.digest(path) != source["sha256"]:
            raise ValueError("Cloud source checksum mismatch")
        files.append((path, source))
    current = p.ingest(files, root=root, strict=True, selection=manifest["selection"])
    if current["revision"] != manifest["revision"]:
        raise ValueError("Restored revision differs from catalog")
    return current


def publish(root, current, previous, storage, bucket, db):
    if current["fixture"] or sum(s["bytes"] for s in current["sources"]) > 250_000_000:
        raise ValueError("Invalid publication or archive too large")
    known = {object_key(s) for s in (previous or {}).get("sources", [])}
    for path, source in sync.preserved(root, current).values():
        key = object_key(source)
        if not source.get("archive") and key not in known:
            storage.put_object(Bucket=bucket, Key=key, Body=path.read_bytes())
    # The single writer advances the catalog only after every upload succeeds.
    db.execute("""INSERT INTO floatchat.catalog (id, manifest) VALUES (1, %s::jsonb)
                  ON CONFLICT (id) DO UPDATE SET manifest=excluded.manifest""",
               (json.dumps(current),))
    db.commit()


def main():
    import boto3
    import psycopg
    from botocore.config import Config

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["restore", "sync"])
    args = parser.parse_args()
    account = os.environ["R2_ACCOUNT_ID"]
    if not re.fullmatch("[0-9a-f]{32}", account):
        raise ValueError("Invalid R2 account ID")
    storage = boto3.client("s3", endpoint_url=f"https://{account}.r2.cloudflarestorage.com",
                           region_name="auto", aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                           aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                           config=Config(request_checksum_calculation="when_required"))
    bucket = os.environ["R2_BUCKET"]
    root = Path("data")
    with psycopg.connect(os.environ["CATALOG_URL"], sslmode="require", connect_timeout=15,
                         prepare_threshold=None) as db:
        row = db.execute("SELECT manifest FROM floatchat.catalog WHERE id=1").fetchone()
        db.commit()
        previous = row[0] if row else None
        if previous:
            restore(root, previous, storage, bucket)
        else:
            p.bootstrap_demo(root)
        if args.action == "sync":
            current = sync.update(root, 2021)
            subprocess.run([sys.executable, "-m", "pipelines.argo.pipeline", "verify"], check=True)
            if not previous or previous["revision"] != current["revision"]:
                publish(root, current, previous, storage, bucket, db)
                with open(os.environ["GITHUB_OUTPUT"], "a") as output:
                    print("changed=true", file=output)


if __name__ == "__main__":
    main()
