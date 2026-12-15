import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import time
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, build_opener

from db.store import SnapshotMissing, engine, records, readings, snapshot, publish
from packages.ocean.contracts import BGC, DOMAIN, METHOD, PILOT_REGIONS
from packages.ocean.science import select_value
from .fixture import create_fixture
from .netcdf import clean, item, number, parse, read

S3_ROOT = "https://argo-gdac-sandbox.s3.eu-west-3.amazonaws.com/pub"
MIRRORS = (
    ("https://data-argo.ifremer.fr", "https://data-argo.ifremer.fr"),
    ("https://nrlgodae1.nrlmry.navy.mil/pub/outgoing/argo", "https://nrlgodae1.nrlmry.navy.mil/pub/outgoing/argo"),
    ("https://usgodae.org/pub/outgoing/argo", "https://usgodae.org/pub/outgoing/argo"),
    (S3_ROOT, S3_ROOT + "/idx"),
)
MAX_FILE = 18_000_000
MAX_INDEX = 290_000_000
ARCHIVE = Path(__file__).resolve().parents[2] / "data" / "argo-sample"
INDEX_PATH = re.compile(r"[a-z0-9]+/[0-9]{5,8}/profiles/(?:[RDBS]{1,2})[0-9]{5,8}_[0-9]+D?\.nc")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".partial")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf8")
    tmp.replace(path)


def check_url(url):
    hosts = os.getenv("ARGO_HOSTS", ",".join(urlparse(root).hostname for root, _ in MIRRORS)).split(",")
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc not in hosts or parsed.username:
        raise ValueError("Argo input must use a configured GDAC HTTPS host.")


class Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, path, limit):
    check_url(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    for retry in range(2):
        try:
            deadline = time.monotonic()+(240 if limit==MAX_INDEX else 45)
            with build_opener(Redirects()).open(url, timeout=8) as response, partial.open("wb") as out:
                expected = int(response.headers.get("Content-Length") or 0)
                if expected > limit:
                    raise ValueError("Advertised file exceeds byte limit")
                total = 0
                while block := response.read(128*1024):
                    total += len(block)
                    if total > limit or time.monotonic()>deadline:
                        raise ValueError("Source exceeds download budget")
                    out.write(block)
                if expected and total != expected:
                    raise OSError("Partial download")
            partial.replace(path)
            return
        except (OSError, URLError) as error:
            if retry == 1:
                raise RuntimeError(f"{urlparse(url).hostname}: {error}") from error
        finally:
            partial.unlink(missing_ok=True)


def index_groups(index, data_root, year, bgc):
    groups = defaultdict(list)
    with gzip.open(index,"rt",encoding="ascii",errors="replace") as file:
        for row in csv.DictReader(line for line in file if not line.startswith("#")):
            date = row.get("date") or ""
            path = row.get("file") or ""
            update = row.get("date_update") or ""
            if not (date.startswith(str(year)) and date[4:6] in {"01","03","07"}
                    and date.isdigit() and len(date)==14 and INDEX_PATH.fullmatch(path)):
                continue
            if bgc:
                params = (row.get("parameters") or "").split()
                modes = (row.get("parameter_data_mode") or "").replace(" ", "")
                if not any(param in BGC and mode in {"A", "D"} for param, mode in zip(params, modes)):
                    continue
            try:
                x,y = float(row["longitude"]),float(row["latitude"])
            except (KeyError, TypeError, ValueError):
                continue
            zone = ("Arabian Sea" if 52<=x<=76 and 8<=y<=25 else
                    "Equatorial" if 45<=x<=100 and -5<=y<=5 else "")
            if zone:
                relative = "dac/" + path
                groups[zone,date[4:6],bgc].append(dict(path=relative,url=f"{data_root}/{relative}",
                                                       update=update,time=date))
    return groups


def discover(root, year):
    groups = {}
    problems = []
    for bgc, filename in ((False, "ar_index_global_prof.txt.gz"), (True, "argo_synthetic-profile_index.txt.gz")):
        for data_root, index_root in MIRRORS:
            try:
                index = root / f"index-{urlparse(index_root).hostname}-{filename}"
                download(f"{index_root}/{filename}", index, MAX_INDEX)
                found = index_groups(index, data_root, year, bgc)
                if found:
                    groups.update(found)
                    break
                problems.append(f"{index_root}/{filename}: no matching entries")
            except (RuntimeError, ValueError, OSError, EOFError, csv.Error) as error:
                problems.append(str(error))
        if not bgc and not groups:
            raise RuntimeError("No core GDAC selections. " + " | ".join(problems))
    selections = []
    for (zone,month,bgc), candidates in sorted(groups.items()):
        by_float = defaultdict(list)
        for row in sorted(candidates,key=lambda row:(row["time"],row["path"])):
            by_float[row["path"].split("/")[2]].append(row)
        floats = sorted(by_float, key=lambda wmo:(-len(by_float[wmo]),wmo))[:3 if bgc else 8]
        selections.append([row for wmo in floats for row in by_float[wmo][:2 if bgc else 4]])
    selection = {row["path"]:row for rows in itertools.zip_longest(*selections) for row in rows if row}
    selected = list(selection.values())[:220]
    write_json(root/"discovery.json",dict(year=year,bounds=list(DOMAIN),sources=selected,
               adjusted_bgc_selected=any(key[2] for key in groups),mirror_diagnostics=problems))
    return selected


def cache_key(source):
    update = source.get("index_update", source["update"])
    return hashlib.sha256((source["path"]+update).encode()).hexdigest()[:16]


def fetch(root, selection):
    def one(source, budget):
        relative = source["path"].removeprefix("dac/")
        if not INDEX_PATH.fullmatch(relative):
            raise ValueError("Invalid GDAC profile path")
        file = root/"cache"/cache_key(source)/Path(relative).name
        sidecar = file.with_suffix(".json")
        if file.exists() and sidecar.exists():
            cached = json.loads(sidecar.read_text())
            if file.stat().st_size <= budget and digest(file) == cached["sha256"]:
                return file, dict(cached,index_update=source["update"])
        download(source["url"], file, budget)
        info = dict(source,index_update=source["update"],sha256=digest(file),retrieved=now(),bytes=file.stat().st_size)
        write_json(sidecar,info)
        return file,info
    # Three in-flight downloads. Argo classic files are typically under 100 KB.
    files = []
    remaining = 100_000_000
    with ThreadPoolExecutor(max_workers=3) as pool:
        for start in range(0,len(selection),3):
            batch=selection[start:start+3]
            budget=min(MAX_FILE,remaining//len(batch))
            if budget<=0:
                raise ValueError("Snapshot exceeds the total source byte budget")
            futures=[pool.submit(one,item,budget) for item in batch]
            for future in futures:
                file,source=future.result()
                remaining-=source["bytes"]
                files.append((file,source))
    return files


def local_sources(directory, fixture=False):
    files = sorted(directory.rglob("*.nc"))[:400]
    selection = []
    for file in files:
        relative = file.relative_to(directory).as_posix()
        archive = directory.resolve() == ARCHIVE.resolve()
        url = f"https://data-argo.ifremer.fr/dac/{relative}" if archive else None
        record = {"path": "dac/"+relative if archive else relative, "url": url,
                  "bytes": file.stat().st_size, "sha256":digest(file) if file.stat().st_size<=MAX_FILE else None}
        if archive:
            record.update(archive=f"https://github.com/euroargodev/argopy-data/blob/master/ftp/dac/{relative}",
                          git_blob=hashlib.sha1(f"blob {record['bytes']}\0".encode()+file.read_bytes()).hexdigest())
        selection.append((file, record))
    return selection


def priority(profile):
    return (profile["mode"] == "D", profile["source_update"], profile["mode"] == "A", profile["source_file"])


def ingest(files, fixture=False, root=Path("data"), strict=False, *, replace_active=True, parent=None, selection=None, restored=None):
    profiles = {}
    quarantine = []
    source_list = []
    for path, source in files:
        source = dict(source)
        try:
            if not 0 < path.stat().st_size <= MAX_FILE or digest(path) != source["sha256"]:
                raise ValueError("Source bytes differ from the manifest or exceed the limit")
            bounds = PILOT_REGIONS.get(source.get("region"), DOMAIN)
            incoming = list(parse(path, source, bounds=bounds, fixture=fixture))
            if parent and not incoming:
                raise ValueError("No in-domain profiles in a scheduled source")
            source["update"] = max((p["source_update"] for p in incoming), default=source.get("update",""))
            source["included_profiles"] = len(incoming)
            source_list.append(source)
            for profile in incoming:
                key = profile["id"]
                if key not in profiles or priority(profile)>priority(profiles[key]):
                    profiles[key] = profile
        except (OSError, IndexError, TypeError, ValueError, KeyError, ImportError) as error:
            quarantine.append({"path":source["path"],"reason":str(error)})
    if quarantine:
        write_json(root/"quarantine.json",quarantine)
    if strict and quarantine or not profiles:
        raise ValueError(f"No publishable complete snapshot. {len(quarantine)} failed files. {quarantine[:2]}")
    # Keep synthetic-grid BGC observations on their own levels. When a core
    # cycle already exists, do not count the core fields from that synthetic product.
    core = {(p["wmo"],p["cycle"],p["direction"]) for p in profiles.values() if p["product"]=="core"}
    dataset = []
    for p in sorted(profiles.values(),key=lambda value:value["id"]):
        if p["product"]=="synthetic" and (p["wmo"],p["cycle"],p["direction"]) in core:
            p["observations"] = [o for o in p["observations"] if o["variable"] in BGC]
        if p["observations"]:
            dataset.append(p)
    checks = spot_check(dataset, {s["path"]:p for p,s in files})
    if len(checks) < 5 or len({c["profile"] for c in checks}) < 2:
        raise ValueError("At least five valid measurements across two profiles are needed to publish")
    record_hashes = {p["id"]:hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest() for p in dataset}
    if parent and (not parent["record_hashes"].keys() <= record_hashes.keys() or len(dataset)>4000):
        raise ValueError("Sync would lose historical profiles or exceed the map capacity")
    fingerprint = json.dumps([METHOD,fixture,record_hashes,{s["path"]:s["sha256"] for s in source_list}],sort_keys=True)
    revision = ("fixture-" if fixture else "argo-")+hashlib.sha256(fingerprint.encode()).hexdigest()[:12]
    usable = defaultdict(set)
    coverage = defaultdict(set)
    for p in dataset:
        if p["position_qc"] != "1" or p["time_qc"] != "1":
            continue
        for o in p["observations"]:
            row,_ = select_value(p,o,"strict")
            if row and row["depth_m"]<=500:
                usable[o["variable"]].add(p["id"])
                if o["variable"]=="TEMP" and 52<=p["lon"]<=76 and 8<=p["lat"]<=25:
                    coverage[p["time"][:7]].add(p["id"])
    worthwhile = sorted((k for k,v in coverage.items() if len(v)>=2))
    dates = sorted(p["time"] for p in dataset)
    windows = [DOMAIN] + [PILOT_REGIONS[s["region"]] for s in source_list if s.get("region") in PILOT_REGIONS]
    extent = [op(w[i] for w in windows) for i,op in enumerate((min,min,max,max))]
    m = dict(revision=revision, fixture=fixture, published=now(), method=METHOD, bounds=extent,
             selection=selection or "Bounded GDAC files or explicit local directory", dates=[dates[0],dates[-1]],
             profiles=len(dataset), floats=len({p["wmo"] for p in dataset}), variables={k:len(v) for k,v in usable.items()},
             arabian_months=worthwhile, argo_source=not fixture, measurements=sum(len(p["observations"]) for p in dataset),
             sources=source_list, record_hashes=record_hashes, verification=checks, failed=quarantine)
    if restored:
        if revision!=restored["revision"]:
            raise ValueError("Restored revision differs from catalog")
        m["published"]=restored["published"]
    previous=restored or parent or {}
    arrivals=previous.get("arrivals",{})
    m["arrivals"]={pid:arrivals.get(pid,previous.get("published",m["published"]))
                   if pid in previous.get("record_hashes",{}) else m["published"] for pid in record_hashes}
    if restored:
        m["new_profiles"]=restored.get("new_profiles",[])
    else:
        m["new_profiles"]=[uid for uid in record_hashes if parent and uid not in previous["record_hashes"]]
    stats = publish(engine(write=True),m,dataset,replace_active=replace_active,expected_revision=parent["revision"] if parent else None)
    write_json(root/"manifests"/f"{revision}.json",m)
    print(json.dumps(dict(revision=revision,profiles=m["profiles"],floats=m["floats"],dates=m["dates"],
                          arabian_months=worthwhile,failed=len(quarantine), **stats), indent=2))
    return m


def spot_check(dataset, paths):
    checks = []
    for p in sorted(dataset,key=lambda p:p["time"]):
        if p["position_qc"]!="1" or p["time_qc"]!="1":
            continue
        valid = list(itertools.islice((row for o in p["observations"] if o["variable"] in ("TEMP","PSAL")
                                       and (row:=select_value(p,o,"strict")[0])),3))
        if not valid:
            continue
        with read(paths[p["source_file"]]) as (variables,_):
            for row in valid:
                name = row["variable"]+("_ADJUSTED" if row["value_field"]=="adjusted" else "")
                pressure = "PRES"+("_ADJUSTED" if row["pressure_field"]=="pressure_adjusted" else "")
                i,j = p["source_index"],row["level"]
                assert number(variables[name],item(variables,name,i)[j]) == row["value"]
                assert number(variables[pressure],item(variables,pressure,i)[j]) == row["pressure_dbar"]
                assert clean(item(variables,name+"_QC",i)[j]) == row["qc"]
                assert clean(item(variables,pressure+"_QC",i)[j]) == row["pressure_qc"]
                checks.append(dict(file=p["source_file"],profile=p["id"],i=i,j=j,field=name,value=row["value"],
                                   qc=row["qc"],pressure_field=pressure,pressure=row["pressure_dbar"],depth=row["depth_m"]))
        if len(checks)>=6:
            break
    return checks


def bootstrap_demo(root):
    with engine(write=True).connect() as con:
        try:
            active = snapshot(con)
        except SnapshotMissing:
            active = None
    if active and not active["fixture"]:
        print(f"Keeping active Argo snapshot {active['revision']}")
        return active
    return ingest(local_sources(ARCHIVE),root=root,strict=True,replace_active=False)


def main():
    parser = argparse.ArgumentParser(description="Bounded Argo snapshot pipeline")
    parser.add_argument("command",choices=["discover","fetch","ingest","index","verify","refresh","demo","bootstrap","fixture"])
    parser.add_argument("--data",type=Path,default=Path(os.getenv("DATA_DIR","data")))
    parser.add_argument("--local",type=Path)
    parser.add_argument("--year",type=int,default=2023)
    args = parser.parse_args()
    root = args.data
    if args.command=="discover":
        print(f"Selected {len(discover(root,args.year))} files")
    elif args.command=="fetch":
        print(f"Cached {len(fetch(root,json.loads((root/'discovery.json').read_text())['sources']))} files")
    elif args.command=="fixture":
        create_fixture(root/"fixture")
        ingest(local_sources(root/"fixture",True),True,root,True)
    elif args.command=="bootstrap":
        bootstrap_demo(root)
    elif args.command in {"demo","ingest"}:
        directory = args.local or (ARCHIVE if args.command=="demo" else None)
        files = local_sources(directory) if directory else fetch(root,json.loads((root/'discovery.json').read_text())["sources"])
        ingest(files,root=root,strict=True)
    elif args.command=="verify":
        with engine().connect() as con:
            m = snapshot(con)
            ps = records(con,m["revision"])
            index = {p["id"]:dict(p,observations=[]) for p in ps}
            for pid, o in readings(con,m["revision"],list(index)):
                index[pid]["observations"].append(o)
            base = args.local or (root/"fixture" if m["fixture"] else ARCHIVE)
            paths = {}
            for s in m["sources"]:
                relative = s["path"]
                cached = root/"cache"/cache_key(s)/Path(relative).name
                candidates = (base/relative, base/relative.removeprefix("dac/"), cached, ARCHIVE.parent/"pilot"/Path(relative).name)
                source = next((p for p in candidates if p.is_file() and digest(p)==s["sha256"]),None)
                if source is None:
                    raise ValueError("Snapshot source checksum mismatch")
                paths[s["path"]] = source
            assert len(ps)==m["profiles"]
            checks = spot_check(index.values(),paths)
            assert len(checks)>=5
            print(json.dumps(checks,indent=2))
    elif args.command=="refresh":
        ingest(fetch(root,discover(root,args.year)),root=root,strict=True)
    elif args.command=="index":
        from services.mcp.retrieval import index_snapshot
        with engine().connect() as con:
            print(index_snapshot(con,snapshot(con)))
if __name__=="__main__":
    main()
