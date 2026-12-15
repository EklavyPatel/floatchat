from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import re

import numpy as np
from scipy.io import netcdf_file

from packages.ocean.contracts import BGC, DOMAIN, VARIABLES


@contextmanager
def read(path):
    with open(path, "rb") as stream:
        signature = stream.read(4)
    if signature[:3] == b"CDF" and signature[3] in (1, 2):
        with netcdf_file(path, "r", mmap=False) as dataset:
            yield dataset.variables, dataset.dimensions
        return
    from netCDF4 import Dataset

    with Dataset(path) as dataset:
        yield dataset.variables, {name: len(value) for name, value in dataset.dimensions.items()}


def clean(value):
    if value is None:
        return ""
    values = np.ma.asarray(value).compressed()
    if not values.size:
        return ""
    if values.dtype.kind == "S":
        return b"".join(values).decode("ascii", "replace").strip(" \x00")
    return "".join(map(str, values)).strip()


def attr(var, name, default=None):
    return getattr(var, name, default)


def item(variables, name, index=None):
    if (var := variables.get(name)) is None:
        return None
    if index is None:
        return var[:]
    return var[index] if var.dimensions and var.dimensions[0] == "N_PROF" else var[:]


def number(var, raw):
    if np.ma.is_masked(raw) or raw is None:
        return None
    value = float(raw)
    if not np.isfinite(value) or abs(value) >= 9e35:
        return None
    for key in ("_FillValue", "missing_value"):
        if any(value == marker for marker in np.atleast_1d(attr(var, key, np.nan))):
            return None
    return value


def timestamp(variables, i):
    juld = variables["JULD"]
    julian = number(juld, item(variables, "JULD", i))
    if julian is None:
        return None
    units = clean(attr(juld, "units"))
    calendar = clean(attr(juld, "calendar", "standard"))
    if calendar not in {"gregorian", "proleptic_gregorian", "standard"}:
        raise ValueError(f"Unsupported UTC calendar {calendar}")
    match = re.fullmatch(r"(days?|hours?|minutes?|seconds?) since (.+)", units, re.I)
    if not match:
        raise ValueError(f"Unsupported time units {units!r}")
    origin = datetime.fromisoformat(match[2].strip().removesuffix(" UTC").replace("Z", "+00:00"))
    origin = origin.replace(tzinfo=timezone.utc) if origin.tzinfo is None else origin.astimezone(timezone.utc)
    key = match[1].lower().rstrip("s") + "s"
    return (origin + timedelta(**{key: julian})).isoformat(timespec="microseconds").replace("+00:00", "Z")


def parse(path, source, bounds=DOMAIN, fixture=False):
    west, south, east, north = bounds
    with read(path) as (variables, dims):
        if not 0 < dims.get("N_PROF", 0) <= 2000 or not 0 < dims.get("N_LEVELS", 0) <= 10000:
            raise ValueError("Expected bounded N_PROF and N_LEVELS dimensions")
        if dims["N_PROF"] * dims["N_LEVELS"] > 1_200_000:
            raise ValueError("Profile grid exceeds the import limit")
        kind = clean(item(variables, "DATA_TYPE"))
        for field in ("PRES","PRES_ADJUSTED"):
            if field in variables and clean(attr(variables[field],"units")).lower() not in {"decibar","decibars","dbar"}:
                raise ValueError("Unknown pressure unit")
        known_fixture = kind == "FLOATCHAT_TEST_FIXTURE" or path.name == "synthetic-test.nc"
        if known_fixture != fixture:
            raise ValueError("Generated fixtures must be loaded separately with the fixture command.")
        product = "synthetic" if path.name.startswith(("SR", "SD")) or "synthetic" in kind.lower() else "core"
        updated = clean(item(variables, "DATE_UPDATE")) or source.get("update", "")
        seen = {}
        for i in range(dims["N_PROF"]):
            get = lambda name: item(variables, name, i)
            wmo, direction = clean(get("PLATFORM_NUMBER")), clean(get("DIRECTION"))
            cycle = number(variables.get("CYCLE_NUMBER"), get("CYCLE_NUMBER"))
            lat = number(variables.get("LATITUDE"), get("LATITUDE"))
            lon = number(variables.get("LONGITUDE"), get("LONGITUDE"))
            time = timestamp(variables, i)
            if (not re.fullmatch(r"[0-9]{5,8}", wmo) or cycle is None or cycle < 0 or not time
                    or lat is None or lon is None or not (west <= lon <= east and south <= lat <= north)):
                continue
            mode = clean(get("DATA_MODE"))
            scheme = " ".join(clean(get("VERTICAL_SAMPLING_SCHEME")).split())
            # The full scheme is stored. Only its sampling family and its occurrence
            # ordinal distinguish parallel profiles in the same source cycle.
            family = scheme.split(":")[0].lower()
            identity = (wmo, int(cycle), direction, family)
            ordinal = seen.get(identity, 0)
            seen[identity] = ordinal + 1
            uid = sha256(repr((*identity, ordinal, product)).encode()).hexdigest()[:24]
            params = get("STATION_PARAMETERS")
            modes = get("PARAMETER_DATA_MODE")
            by_parameter = ({clean(p): clean(m) for p, m in zip(params, modes)}
                            if params is not None and modes is not None else {})
            level_data = {}
            for var in VARIABLES:
                base = get(var)
                adj = get(var + "_ADJUSTED")
                if base is None and adj is None:
                    continue
                level_data[var] = (base, adj, get(var + "_QC"), get(var + "_ADJUSTED_QC"),
                                   get(var + "_ADJUSTED_ERROR"))
            if "PRES" not in level_data:
                continue
            observations = []
            for level in range(dims["N_LEVELS"]):
                def values(name):
                    raw, adj, raw_qc, adj_qc, error = level_data[name]
                    return (number(variables.get(name), raw[level]) if raw is not None else None,
                            number(variables.get(name+"_ADJUSTED"), adj[level]) if adj is not None else None,
                            clean(raw_qc[level]) if raw_qc is not None else "",
                            clean(adj_qc[level]) if adj_qc is not None else "",
                            number(variables.get(name+"_ADJUSTED_ERROR"), error[level]) if error is not None else None)
                pr, pa, pr_qc, pa_qc, pe = values("PRES")
                if pr is None and pa is None:
                    continue
                for var in level_data:
                    raw, adj, raw_qc, adj_qc, error = values(var)
                    if raw is None and adj is None:
                        continue
                    var_mode = by_parameter.get(var, "" if var in BGC else mode)
                    unit_var = variables.get(var + "_ADJUSTED" if var_mode in ("A", "D") else var)
                    observations.append({
                        "level": level, "variable": var, "mode": var_mode,
                        "raw": raw, "adjusted": adj, "raw_qc": raw_qc, "adjusted_qc": adj_qc,
                        "error": error, "source_unit": clean(attr(unit_var, "units")),
                        "pressure_mode": by_parameter.get("PRES", mode), "pressure_error": pe,
                        "pressure_raw": pr, "pressure_adjusted": pa,
                        "pressure_raw_qc": pr_qc, "pressure_adjusted_qc": pa_qc,
                    })
            if observations:
                yield {
                    "id": uid, "wmo": wmo, "cycle": int(cycle), "direction": direction, "scheme": scheme,
                    "family": family, "ordinal": ordinal, "time": time, "lat": lat, "lon": lon,
                    "position_qc": clean(get("POSITION_QC")), "time_qc": clean(get("JULD_QC")),
                    "mode": mode, "source_index": i, "source_file": source["path"],
                    "source_url": source.get("url"), "source_update": updated,
                    "product": product, "observations": observations,
                }
