"""Scheduled, bounded core Argo imports. Run separately from the read-only API."""
import argparse
import csv
from datetime import datetime, timezone
import fcntl
import gzip
import json
import os
from pathlib import Path
import shutil
import sys
import time

from packages.ocean.contracts import PILOT_REGIONS, REGIONS
from packages.ocean.science import distance_km
from . import pipeline as p

INDEX = "ar_index_global_prof.txt.gz"
RESERVE = 1_000_000_000
INTERVAL = 24 * 3600
BASELINE_RADIUS_KM = 150


def select_core(index, base, since, cutoff, *, baseline=False):
    """Annual regional coverage plus bounded monthly samples for the research demo."""
    targets = {("Arabian Sea","202301"), ("Arabian Sea","202307"),
               ("Equatorial Indian Ocean","202303")}
    targets.update((region, "202307") for region in ("Bermuda","Hawaii"))
    monthly = {target: {} for target in targets}
    # Last February and July positions of the 2019 demonstration cast series.
    anchors = {"02": (64.173, 15.709), "07": (62.227, 15.541)}
    nearby = {}
    picks = {}
    global_windows = os.getenv("ARGO_GLOBAL")=="1"
    with gzip.open(index, "rt", encoding="ascii", errors="replace") as stream:
        for row in csv.DictReader(line for line in stream if not line.startswith("#")):
            stamp = row.get("date") or ""
            if len(stamp) != 14 or not stamp.isdigit() or stamp > cutoff:
                continue
            prior = baseline and "2004" <= stamp[:4] < "2019" and stamp[4:6] in anchors
            if stamp < str(since) and not prior:
                continue
            try:
                x, y = float(row["longitude"]), float(row["latitude"])
            except (KeyError, TypeError, ValueError):
                continue
            path = row.get("file") or ""
            if not p.INDEX_PATH.fullmatch(path) or Path(path).name[0] not in "DR":
                continue
            if prior and 60 < x < 66 and 14 < y < 18:
                distance = distance_km((x, y), anchors[stamp[4:6]])
                if distance <= BASELINE_RADIUS_KM:
                    candidates = nearby.setdefault(stamp[:6], {})
                    wmo = path.split("/")[1]
                    rank = (Path(path).name[0] != "D", distance, path)
                    if wmo not in candidates or rank < candidates[wmo][0]:
                        candidates[wmo] = (rank, dict(path="dac/" + path, url=f"{base}/dac/{path}",
                            time=stamp, update=row.get("date_update") or stamp, region="Arabian Sea"))
            if stamp < str(since):
                continue
            for region, (w, s, e, n) in REGIONS.items():
                if w <= x <= e and s <= y <= n:
                    target = (region, stamp[:6])
                    if target in monthly:
                        # No selection on values. Prefer delayed processing, then mid-month.
                        wmo = path.split("/")[1]
                        rank = (Path(path).name[0]!="D",abs(int(stamp[6:8])-15),path)
                        if wmo not in monthly[target] or rank < monthly[target][wmo][0]:
                            relative = "dac/" + path
                            monthly[target][wmo] = (rank,dict(path=relative,url=f"{base}/{relative}",
                                time=stamp,update=row.get("date_update") or stamp,region=region))
                    if region in PILOT_REGIONS and not global_windows:
                        break
                    # One latest core cast per additional window, preserving prior imports.
                    key = (region, "latest" if region in PILOT_REGIONS else stamp[:4])
                    if key not in picks or (stamp, path) > (picks[key]["time"], picks[key]["path"][4:]):
                        relative = "dac/" + path
                        picks[key] = dict(path=relative, url=f"{base}/{relative}", time=stamp,
                                          update=row.get("date_update") or stamp, region=region)
                    break
    unique = {picks[key]["path"]:picks[key] for key in sorted(picks)}
    for target in sorted(monthly):
        for _,source in sorted(monthly[target].values(), key=lambda pair:pair[0])[:4]:
            unique[source["path"]] = source
    for month in sorted(nearby):
        for _,source in sorted(nearby[month].values(), key=lambda pair:pair[0])[:2]:
            unique[source["path"]] = source
    return list(unique.values())


def select_bgc(index,base,since,cutoff):
    """Stream the synthetic-profile index. Retain at most one candidate per study window."""
    from packages.ocean.contracts import BGC
    best={}
    with gzip.open(index,"rt",encoding="ascii",errors="replace") as stream:
        for row in csv.DictReader(line for line in stream if not line.startswith("#")):
            stamp=row.get("date") or ""
            update=row.get("date_update") or ""
            path=row.get("file") or ""
            if not (len(stamp)==len(update)==14 and stamp.isdigit() and update.isdigit()
                    and str(since)<=stamp<=cutoff and update<=cutoff and p.INDEX_PATH.fullmatch(path)
                    and Path(path).name.startswith(("SR","SD"))):
                continue
            params=(row.get("parameters") or "").split()
            modes=(row.get("parameter_data_mode") or "").replace(" ","")
            if len(params)!=len(modes) or not any(k in BGC and m in "AD" for k,m in zip(params,modes)):
                continue
            try:
                x,y=float(row["longitude"]),float(row["latitude"])
            except (KeyError,TypeError,ValueError):
                continue
            for name,(w,s,e,n) in REGIONS.items():
                if w<=x<=e and s<=y<=n:
                    rank=(stamp,update,path)
                    if name not in best or rank>best[name][0]:
                        best[name]=(rank,dict(path="dac/"+path,url=base+"/dac/"+path,
                                              region=name,update=update,time=stamp))
                    break
    return [best[k][1] for k in sorted(best)]


def preserved(root, active):
    files = {}
    for source in active["sources"]:
        rel = source["path"]
        path = (p.ARCHIVE / rel.removeprefix("dac/") if source.get("archive")
                else root / "cache" / p.cache_key(source) / Path(rel).name)
        if source.get("pilot"):
            from .pilot import HERE
            path=HERE/Path(rel).name
        if not path.is_file() or p.digest(path) != source["sha256"]:
            raise ValueError("Active source unavailable locally. Restore the source cache before syncing.")
        files[rel] = (path, source)
    return files


def update(root, since):
    if shutil.disk_usage(root).free < RESERVE + p.MAX_INDEX + 100_000_000:
        raise ValueError("Low disk space. Free at least 1.4 GB before syncing.")
    active = p.bootstrap_demo(root)
    files = preserved(root, active)
    pinned=len(files)
    if os.getenv("ARGO_PILOT")=="1":
        from .pilot import include
        include(files)
    errors = []
    cutoff = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    if not 1997 <= since <= int(cutoff[:4]):
        raise ValueError("Choose a start year between 1997 and the present.")
    index = root / "sync-index.gz"
    for base, index_root in p.MIRRORS:
        try:
            p.download(f"{index_root}/{INDEX}", index, p.MAX_INDEX)
            selection = select_core(index, base, since, cutoff, baseline=True)
            if not selection:
                raise ValueError("Empty regional selection")
            changes = [s for s in selection if s["path"] not in files or
                       files[s["path"]][1].get("index_update", "") < s["update"]]
            limit=max(1,min(80,int(os.getenv("ARGO_BATCH_LIMIT","60"))))
            changes=sorted(changes,key=lambda s:s["time"],reverse=True)[:limit]
            bgc_limit=max(0,min(len(REGIONS),int(os.getenv("ARGO_BGC_LIMIT","0"))))
            if bgc_limit:
                index.unlink(missing_ok=True)
                p.download(f"{index_root}/argo_synthetic-profile_index.txt.gz",index,p.MAX_INDEX)
                candidates=select_bgc(index,base,since,cutoff)
                if not candidates:
                    raise ValueError("No eligible regional BGC files")
                additions=[s for s in candidates if s["path"] not in files or
                           files[s["path"]][1].get("index_update","")<s["update"]]
                # Prefer windows without a previous scheduled sample when capacity is tight.
                latest={name:max((s.get("time","") for _,s in files.values() if s.get("region")==name),
                                 default="") for name in REGIONS}
                changes.extend(sorted(additions,key=lambda s:latest[s["region"]])[:bgc_limit])
            if not changes and pinned==len(files):
                return active
            new = p.fetch(root, changes)
            break
        except (OSError, EOFError, ValueError, RuntimeError, csv.Error) as exc:
            errors.append(str(exc))
        finally:
            index.unlink(missing_ok=True)
    else:
        raise RuntimeError("GDAC sync unavailable. " + " | ".join(errors))
    for path, source in new:
        files[source["path"]] = (path, source)
    if len(files) > 400 or shutil.disk_usage(root).free < RESERVE + active["measurements"] * 1400:
        raise ValueError("Archive capacity reached. Increase storage or review archive limits.")
    return p.ingest(list(files.values()), root=root, strict=True, parent=active,
                    selection=f"Sparse retained samples, optional pinned and BGC windows. Target newest indexed core file per year and region since {since} "
                              "(Arabian Sea, Bay of Bengal, equatorial Indian Ocean) with up to four floats "
                              "per targeted 2023 month where covered (Arabian Sea Jan and Jul, equatorial Mar, Bermuda and Hawaii Jul) "
                              "and up to two nearby floats per February and July in 2004–2018 for 2019 comparisons")


def run(root, since, scheduled=False):
    root.mkdir(parents=True, exist_ok=True)
    status = root / "sync-status.json"
    with (root / "sync.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = json.loads(status.read_text()) if status.exists() else {}
        if (scheduled and previous.get("since") == since and previous.get("state") == "ok"
                and p.bootstrap_demo(root)["revision"] == previous.get("revision")):
            elapsed = time.time() - datetime.fromisoformat(previous["checked"]).timestamp()
            if 0 <= elapsed < INTERVAL:
                return INTERVAL - elapsed
        info = dict(state="checking", started=p.now(), since=since, last_success=previous.get("last_success"))
        p.write_json(status, info)
        try:
            result = update(root, since)
            from .deliver import deliver
            from db.store import engine
            deliver(engine(write=True))
        except Exception as error:
            p.write_json(status, dict(info, state="failed", checked=p.now(), reason=type(error).__name__))
            raise
        checked = p.now()
        p.write_json(status, dict(info, state="ok", checked=checked, last_success=checked,
                                  revision=result["revision"]))
        print("GDAC checked", checked, result["revision"], flush=True)
        return INTERVAL


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", type=int, default=2021)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    root = Path(os.getenv("DATA_DIR", "data"))
    while True:
        try:
            delay = run(root, args.since, args.watch)
        except Exception as exc:
            print(f"Sync failed. Keeping the previous archive. {exc}", file=sys.stderr, flush=True)
            if not args.watch:
                return 1
            delay = INTERVAL if isinstance(exc,ValueError) else 3600
        if not args.watch:
            return 0
        time.sleep(delay)


if __name__ == "__main__":
    sys.exit(main())
