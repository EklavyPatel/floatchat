"""Search quality-accepted samples without joining different depths or profiles."""
from calendar import month_name
from collections import defaultdict
from functools import lru_cache
from itertools import groupby
import re
from threading import Lock

from sqlalchemy import select

from db import store
from .contracts import BGC, REGIONS, VARIABLES
from .query import valid_location
from .science import select_value

ALIASES = {word: code for code, spec in VARIABLES.items()
           for word in [code.lower(), *spec["aliases"]]}
ALIASES.update({"o2": "DOXY", "chl": "CHLA", "chlorophyll-a": "CHLA",
                "ph_in_situ_total": "PH_IN_SITU_TOTAL", "bbp": "BBP700"})
IGNORE = set("find show me from the in on for and with data profiles profile float wmo".split())
INDEX_LOCK = Lock()


def terms(text):
    text = " ".join(text.casefold().split()).replace("₂", "2").replace("₃", "3")
    for phrase, word in (("dissolved oxygen", "oxygen"), ("practical salinity", "salinity"),
                         ("chlorophyll a", "chlorophyll"), ("particle backscatter", "backscatter"),
                         ("sea pressure", "pressure"), ("in situ ph", "ph")):
        text = re.sub(r"\b" + phrase + r"\b", word, text)
    required, other = [], []
    for token in re.findall(r"[\w]+(?:-[\w]+)*", text):
        if token in ALIASES:
            required.append(ALIASES[token])
        elif token not in IGNORE:
            other.append(token)
    return required, other


@lru_cache(maxsize=4)
def _index(db, rev, qc, bgc_only):
    """Retain one shallow sample per distinct combination of accepted variables."""
    index = []
    with db.connect() as con:
        profiles = {p["id"]: p for p in store.records(con, rev) if valid_location(p)}
        m = store.measurements.c
        query = select(m.profile, m.record).where(m.revision == rev)
        if bgc_only:
            query = query.where(m.variable.in_(BGC))
        query = query.order_by(m.profile, m.level).execution_options(yield_per=500)
        for uid, rows in groupby(con.execute(query), key=lambda r: r[0]):
            p = profiles.get(uid)
            if not p:
                continue
            levels = defaultdict(set)
            for _, obs in rows:
                row, _ = select_value(p, obs, qc)
                if row and 0 <= row["depth_m"] <= 12000:
                    levels[row["level"], row["pressure_dbar"], row["depth_m"]].add(row["variable"])
            if not levels:
                continue
            samples = {}
            for k in sorted(levels, key=lambda k: (k[2], k[0])):
                samples.setdefault(frozenset(levels[k]), k)
            regions = [name for name, (w, s, e, n) in REGIONS.items()
                       if w <= p["lon"] <= e and s <= p["lat"] <= n]
            day = p["time"][:10]
            metadata = f'{p["wmo"]} {day} {month_name[int(day[5:7])]} {" ".join(regions)}'
            item = dict(id=uid, wmo=p["wmo"], cycle=p["cycle"], time=p["time"],
                        region=regions[0] if regions else None, lat=p["lat"], lon=p["lon"])
            index.append((item, metadata.casefold(), samples))
    return index


def find_profiles(db, revision=None, qc="strict", parameter=None, offset=0, q="", *, bgc_only=False):
    if bgc_only and parameter is not None and parameter not in BGC:
        raise ValueError("Choose a biogeochemical parameter.")
    required, words = terms(q)
    if parameter:
        required.insert(0, parameter)
    with db.connect() as con:
        manifest = store.snapshot(con, revision)
    rev = manifest["revision"]
    matches = []
    # Avoid multiple simultaneous scans when several clients open the same snapshot.
    with INDEX_LOCK:
        index = _index(db, rev, qc, bgc_only)
    for item, metadata, samples in index:
        if any(word not in metadata for word in words):
            continue
        candidates = [v for v in samples if v.issuperset(required)]
        if not candidates:
            continue
        variables = min(candidates, key=lambda v: (-len(v), samples[v][2], samples[v][0]))
        level, pressure, depth = samples[variables]
        matches.append(dict(item, level=level, pressure=pressure, depth=depth, variables=sorted(variables)))
    matches.sort(key=lambda item: (len(item["variables"]), item["time"], item["id"]), reverse=True)
    return dict(snapshot=rev, fixture=manifest["fixture"], total=len(matches),
                parameter=required[0] if required else None, profiles=matches[offset:offset+20])


def bgc_profiles(db, revision=None, qc="strict", parameter=None, offset=0, q=""):
    return find_profiles(db, revision, qc, parameter, offset, q, bgc_only=True)
