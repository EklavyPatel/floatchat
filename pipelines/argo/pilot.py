"""Optional pinned reference profiles for isolated research demonstrations."""
import json
from pathlib import Path
from . import pipeline as p

HERE=p.ARCHIVE.parent/"pilot"


def sources():
    result=[]
    for source in json.loads((HERE/"manifest.json").read_text()):
        file=HERE/Path(source["path"]).name
        if p.digest(file)!=source["sha256"]:
            raise ValueError("Pinned GDAC file differs")
        result.append((file,source))
    return result


def include(files):
    for path,s in sources():
        files.setdefault(s["path"],(path,s))


if __name__=="__main__":
    from .sync import preserved
    from db.store import engine,snapshot,SnapshotMissing
    try:
        with engine(write=True).connect() as con:
            old=snapshot(con)
    except SnapshotMissing:
        old=None
    if old and old["fixture"]:
        raise ValueError("Use a separate database for observations")
    files=preserved(Path("data"),old) if old else {s["path"]:(f,s) for f,s in p.local_sources(p.ARCHIVE)}
    include(files)
    if not old or len(files)>len(old["sources"]):
        selection="Pinned GDAC demonstration windows, sparse, 2004–2024"
        if old:
            selection="Retained GDAC archive with additional historical and BGC samples"
        p.ingest(list(files.values()),strict=True,parent=old,selection=selection)
