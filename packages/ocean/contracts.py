from datetime import date, timedelta
from math import isfinite
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


Variable = Literal["TEMP", "PSAL", "DOXY", "CHLA", "PRES", "NITRATE", "PH_IN_SITU_TOTAL", "BBP700"]
WMO = Annotated[str, Field(pattern=r"^[0-9]{5,8}$")]
Position = tuple[
    Annotated[float, Field(ge=-180, le=180)],
    Annotated[float, Field(ge=-90, le=90)],
]

VARIABLES = {
    "TEMP": {"name": "Temperature", "unit": "°C", "aliases": ["temperature", "temp", "thermal"]},
    "PSAL": {"name": "Practical salinity", "unit": "PSS-78", "aliases": ["salinity", "psal", "salt"]},
    "DOXY": {"name": "Dissolved oxygen", "unit": "µmol/kg", "aliases": ["oxygen", "doxy"]},
    "CHLA": {"name": "Chlorophyll-a", "unit": "mg/m³", "aliases": ["chlorophyll", "chla"]},
    "PRES": {"name": "Sea pressure", "unit": "dbar", "aliases": ["pressure", "pres"]},
}
VARIABLES.update({
    "NITRATE":{"name":"Nitrate","unit":"µmol/kg","aliases":["nitrate","no3"]},
    "PH_IN_SITU_TOTAL":{"name":"In situ pH (total scale)","unit":"total scale","aliases":["ph","acidity","ph_in_situ_total"]},
    "BBP700":{"name":"Particle backscatter at 700 nm","unit":"m⁻¹","aliases":["backscatter","bbp700"]},
})
BGC = {"DOXY", "CHLA", "NITRATE", "PH_IN_SITU_TOTAL", "BBP700"}
DOI = "https://doi.org/10.17882/42182"
METHOD = "floatchat-1"
DOMAIN = (35, -40, 125, 31)
# These are sampling windows, not boundaries of entire ocean basins.
PILOT_REGIONS = {
    "Southern Ocean": (-180,-90,-1,-60),
    "Arctic": (-65,66,80,90),
    "South Pacific": (-170,-60,-135,-30),
    "North Atlantic": (-52,38,-15,55),
    "Bermuda": (-70, 27, -59, 37),
    "Hawaii": (-165, 15, -150, 27),
}
REGIONS = {
    **PILOT_REGIONS,
    "Arabian Sea": (52, 8, 76, 25),
    "Equatorial Indian Ocean": (45, -5, 100, 5),
    "Bay of Bengal": (80, 7, 98, 24),
}


def rectangle(west, south, east, north):
    if not west < east or not south < north:
        raise ValueError("Bounds must run west to east and south to north.")
    return [(west, south), (east, south), (east, north), (west, north), (west, south)]


def cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def on_segment(a, b, p):
    return (abs(cross(a, b, p)) <= 1e-10
            and all(min(a[i], b[i]) - 1e-10 <= p[i] <= max(a[i], b[i]) + 1e-10 for i in (0, 1)))


class Polygon(Contract):
    type: Literal["Polygon"] = "Polygon"
    coordinates: Annotated[list[Annotated[list[Position], Field(min_length=4, max_length=65)]],
                           Field(min_length=1, max_length=1)]

    @model_validator(mode="after")
    def validate_ring(self):
        ring = self.coordinates[0]
        if ring[0] != ring[-1] or len(set(ring[:-1])) != len(ring) - 1:
            raise ValueError("Use a closed polygon with distinct vertices.")
        edges = list(zip(ring, ring[1:]))
        if any(abs(a[0] - b[0]) > 180 for a, b in edges):
            raise ValueError("The explorer supports polygons within one longitude span.")
        if abs(sum(a[0]*b[1] - b[0]*a[1] for a, b in edges)) < 1e-10:
            raise ValueError("Draw a polygon with a nonzero area.")
        for i, (a, b) in enumerate(edges):
            for j, (c, d) in enumerate(edges[i+2:], i+2):
                if i == 0 and j == len(edges) - 1:
                    continue
                if (cross(a,b,c)*cross(a,b,d) < 0 and cross(c,d,a)*cross(c,d,b) < 0
                        or any(on_segment(u, v, p) for u,v,p in [(a,b,c),(a,b,d),(c,d,a),(c,d,b)])):
                    raise ValueError("Polygon edges must not cross.")
        return self

    def contains(self, point):
        lon, lat = point
        inside = False
        ring = self.coordinates[0]
        for a, b in zip(ring, ring[1:]):
            if on_segment(a, b, point):
                return True
            if (a[1] > lat) != (b[1] > lat):
                if lon < a[0] + (b[0]-a[0])*(lat-a[1])/(b[1]-a[1]):
                    inside = not inside
        return inside


class Period(Contract):
    start: date
    end_exclusive: date
    label: str = Field(default="", max_length=70)
    area: Polygon | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if not 0 < (self.end_exclusive - self.start).days <= 3660:
            raise ValueError("Use a positive UTC date range of up to ten years.")
        return self

    @property
    def title(self):
        return self.label or f"{self.start} to {self.end_exclusive - timedelta(days=1)}"


class Filters(Contract):
    variable: Variable = "TEMP"
    periods: list[Period] = Field(min_length=1, max_length=2)
    area: Polygon | None = None
    point: Position | None = None
    radius_km: float | None = Field(default=None, gt=0, le=3000)
    depth_min: float = Field(default=0, ge=0, le=12000)
    depth_max: float = Field(default=500, ge=0, le=12000)
    bin_m: int = Field(default=25, ge=5, le=500)
    sparse_profiles: int = Field(default=3, ge=1, le=100)
    sparse_floats: int = Field(default=2, ge=1, le=100)
    qc: Literal["strict", "delayed"] = "strict"
    wmo: WMO | None = None
    profile_ids: list[Annotated[str, Field(pattern="^[a-f0-9]{24}$")]] = Field(default_factory=list, max_length=2)
    snapshot: str | None = Field(default=None, max_length=80)
    view: Literal["profile", "compare", "time", "table"] = "profile"

    @model_validator(mode="after")
    def validate_selection(self):
        if not isfinite(self.depth_min) or not isfinite(self.depth_max) or self.depth_min >= self.depth_max:
            raise ValueError("Enter a depth interval with the shallower value first.")
        if (self.point is None) != (self.radius_km is None):
            raise ValueError("Point and radius must be provided together.")
        if (self.depth_max - self.depth_min) / self.bin_m > 500:
            raise ValueError("Choose a larger depth bin for this interval.")
        return self
