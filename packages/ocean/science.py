from math import isfinite, asin, cos, radians, sin, sqrt

from .contracts import BGC, VARIABLES

try:
    from gsw import z_from_p
except ImportError:
    z_from_p = None


def depth_m(pressure, latitude):
    if z_from_p is not None:
        return float(-z_from_p(pressure, latitude))
    # Zero dynamic height and geopotential, as in the two-argument GSW call.
    # Numerical coefficients from TEOS-10's standard-ocean enthalpy polynomial.
    p = pressure * 1e-4
    terms = (9.726613854843870e-4, -2.252956605630465e-5, 2.376909655387404e-6,
             -1.664294869986011e-7, -5.988108894465758e-9, -2.107876881e-9,
             2.8019291329e-10)
    enthalpy = 1e8 * sum(value * p**(i+1) for i, value in enumerate(terms))
    lat = sin(radians(latitude))**2
    gravity = 9.780327 * (1 + (5.2792e-3 + 2.32e-5 * lat) * lat)
    return 2 * enthalpy / (gravity + sqrt(gravity**2 + 2 * 2.26e-7 * gravity * enthalpy))


DEPTH_ENGINE = "GSW z_from_p" if z_from_p else "TEOS-10 GSW reference polynomial (offline)"


def distance_km(a, b):
    """Great-circle distance on the IUGG mean-radius sphere."""
    x, y = map(radians, a)
    u, v = map(radians, b)
    chord = sin((v-y)/2)**2 + cos(y)*cos(v)*sin((u-x)/2)**2
    return 6371.0088 * 2 * asin(sqrt(min(1, chord)))


def select_value(profile, obs, qc):
    mode = obs["mode"]
    pressure_mode = obs["pressure_mode"]
    if obs["variable"] in BGC and mode not in ("A", "D"):
        return None, "BGC requires adjusted values"
    if mode not in ("R", "A", "D") or pressure_mode not in ("R", "A", "D"):
        return None, "unknown data mode"
    if qc == "delayed" and (mode != "D" or pressure_mode != "D"):
        return None, "not delayed mode"
    key = "raw" if mode == "R" else "adjusted"
    pres = "pressure_raw" if pressure_mode == "R" else "pressure_adjusted"
    value, pressure = obs[key], obs[pres]
    if value is None or pressure is None:
        return None, "missing selected value or pressure"
    if obs[f"{key}_qc"] != "1" or obs[f"{pres}_qc"] != "1":
        return None, "measurement or pressure QC"
    if pressure < 0:
        return None, "pressure above sea surface"
    source_unit = obs["source_unit"]
    unit = VARIABLES[obs["variable"]]["unit"]
    normalized=(source_unit or "").lower().strip().replace("μ","µ")
    core={"TEMP":{"degree_celsius","degrees_celsius","degree celsius","°c"},
          "PSAL":{"psu","pss-78","1","dimensionless"},"PRES":{"decibar","decibars","dbar"}}
    if obs["variable"] in core and normalized not in core[obs["variable"]]:
        return None,"incompatible or missing core units"
    if obs["variable"] in BGC:
        allowed={
            "µmol/kg":{"micromole/kg","micromoles/kg","umol/kg","µmol/kg","µmol kg-1"},
            "mg/m³":{"mg/m3","mg m-3","mg/m³"},
            "total scale":{"dimensionless","1","total scale"},
            "m⁻¹":{"m-1","m^-1","1/m","m⁻¹"}
        }
        if normalized not in allowed[unit]:
            return None,"incompatible or missing BGC units"
    if not isfinite(value) or not isfinite(pressure):
        return None,"nonfinite measurement"
    return {
        **obs, "value": value, "pressure_dbar": pressure,
        "depth_m": depth_m(pressure, profile["lat"]), "qc": obs[f"{key}_qc"],
        "pressure_qc": obs[f"{pres}_qc"], "unit": unit, "value_field": key,
        "pressure_field": pres,
    }, None
