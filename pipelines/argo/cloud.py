"""Rebuild an ephemeral query database from private, checksum-addressed NetCDF files."""
import argparse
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


def restore(root, manifest, storage):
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
        if source.get("pilot"):
            from .pilot import HERE
            path=HERE/Path(name).name
        elif source.get("archive"):
            path = archived[name]
        else:
            if not name.startswith("dac/") or not p.INDEX_PATH.fullmatch(name[4:]):
                raise ValueError("Invalid cloud profile path")
            path = root / "cache" / p.cache_key(source) / Path(name).name
            path.parent.mkdir(exist_ok=True, parents=True)
            data = storage.download(key, size)
            if len(data) != size:
                raise ValueError("Cloud source size mismatch")
            path.write_bytes(data)
        if path.stat().st_size != size or p.digest(path) != source["sha256"]:
            raise ValueError("Cloud source checksum mismatch")
        files.append((path, source))
    current = p.ingest(files, root=root, strict=True, selection=manifest["selection"], restored=manifest)
    if current["revision"] != manifest["revision"]:
        raise ValueError("Restored revision differs from catalog")
    if manifest.get("cloud_check"):
        p.write_json(root/"sync-status.json",manifest["cloud_check"])
    return current


def publish(root, current, previous, storage):
    if current["fixture"] or sum(s["bytes"] for s in current["sources"]) > 250_000_000:
        raise ValueError("Invalid publication or archive too large")
    known = {object_key(s) for s in (previous or {}).get("sources", [])}
    for path, source in sync.preserved(root, current).values():
        key = object_key(source)
        if not source.get("archive") and not source.get("pilot") and key not in known:
            storage.upload(key, path.read_bytes())
    # The single writer advances the catalog only after every upload succeeds.
    storage.activate(current)


def main():
    from .supabase import Archive

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["restore", "sync"])
    args = parser.parse_args()
    root = Path("data")
    storage = Archive.connect()
    try:
        previous = storage.active()
        if previous is not None:
            restore(root, previous, storage)
        else:
            p.bootstrap_demo(root)
        if args.action == "sync":
            os.environ.setdefault("ARGO_PILOT","1")
            os.environ.setdefault("ARGO_GLOBAL","1")
            os.environ.setdefault("ARGO_BGC_LIMIT","12")
            started=p.now()
            current = sync.update(root, 2021)
            current["cloud_check"]={"state":"ok","started":started,"last_success":p.now(),
                                    "revision":current["revision"]}
            subprocess.run([sys.executable, "-m", "pipelines.argo.pipeline", "verify"], check=True)
            if not previous or previous["revision"] != current["revision"]:
                publish(root, current, previous, storage)
            else:
                storage.activate(current)
            if os.getenv("GITHUB_ACTIONS") == "true":
                from .monitor import after_publish
                after_publish(storage.client, current)
            if "GITHUB_OUTPUT" in os.environ:
                with open(os.environ["GITHUB_OUTPUT"], "a") as output:
                    print("revision=" + current["revision"], file=output)
    finally:
        storage.client.close()


if __name__ == "__main__":
    main()
