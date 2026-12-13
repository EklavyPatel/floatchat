# Scientific methods

FloatChat reports measurements from the loaded snapshot. A profile is a cast from one float cycle and sampling scheme. Reported float positions have an observation timestamp. Connecting lines illustrate the sequence of those observations, broken after a gap over 45 days.

## Imports and provenance

The demo loads five fixed GDAC files from the public Argopy archive. The bundled manifest lists the archive paths, SHA-256 hashes, GDAC filenames, original update dates, imported counts and six verified source indices. Online discovery scans the official core and synthetic-profile indexes for January, March and July in the supplied year and selects a bounded set by region, month and WMO. The live file checksums are captured on download. A failed required file prevents publication. Reimporting the same content reuses its revision. Revised snapshots can coexist with earlier recipes.

Classic NetCDF is parsed with SciPy. Other NetCDF encodings use the optional netCDF4 reader. Gregorian calendar time units are decoded to UTC. Original profile indices, level indices, direction, scheme, source units, adjustment uncertainty and QC fields are retained. Out-of-domain and invalid-coordinate records are omitted. Revised core records prefer delayed mode and then the source update timestamp. Core observations repeated in an overlapping synthetic product are suppressed by WMO, cycle and direction. The original grid for adjusted BGC is retained separately. No levels from separate products are joined by numerical level index.

## Selection policy

| Field | Selection |
| --- | --- |
| Core with mode R | Raw reading and raw QC |
| Core with mode A or D | Adjusted reading and matching adjusted QC |
| BGC | Per-parameter mode from STATION_PARAMETERS and PARAMETER_DATA_MODE. A or D with adjusted value and QC 1 |
| Pressure | Mode-specific pressure and its matching QC |
| Position and time | Both QC 1 |
| Science default | QC 1 for pressure and the selected variable. Delayed mode can be required for both |

This is a strict display policy for the application. It preserves independently usable variables. A missing adjusted field never falls back to raw. In-situ temperature is in °C. Practical salinity is on PSS-78, a conductivity-based scale. Original units are preserved. BGC comparisons require one compatible unit. Observations with negative pressure are excluded.

TEOS-10 depth uses `-gsw.z_from_p(pressure_dbar, latitude_deg)`. The local build evaluates the equivalent zero-geopotential, zero-dynamic-height expression. The regression test checks against all six published reference values at 4° latitude. Dates use UTC inclusive starts and exclusive ends. The calendar form converts its inclusive end by adding one UTC day. The Indian Ocean geographic registry uses approximate editable GeoJSON bounds with longitude before latitude. Polygon boundary points are included. Point and nearest searches use great-circle distance on the IUGG mean-radius sphere. Positions are ranked by the latest accepted report per WMO before the UTC cutoff.

## Aggregation and evidence

The default 25 m bins start at the query’s shallow limit. Bins include the lower edge, and only the final bin includes its upper edge. Values are reduced to one median per profile per bin, followed by the median across those profile medians. The IQR is calculated across profile medians. Counts cover profiles and distinct floats. The default heuristic labels a bin sparse if fewer than three profiles or two floats contribute. Sparse points remain visible with dotted connections. Differences are **group B minus group A** and require both groups to meet the coverage heuristic with compatible units. Repeated sampling of one float limits interpretation. The archive supports statements about sampled profiles and periods.

Individual curves show accepted measurements. The time view computes medians of profile medians within UTC day/depth cells. Cells without readings remain empty. Analysis rows carry the original indices, source record and revision. Evidence identifies each contributing profile without interpreting the cause of observed differences.

## Globe and 3D region

The globe draws a NASA Blue Marble Next Generation image over a perspective sphere. Argo markers, selection polygons, radial filters and tracks use the same forward projection. Pointer-based selections use the inverse projection to recover longitude and latitude. The image is a historical composite and adds geographic context. Argo positions and timestamps come from the dataset revision in the results header.

The region scene uses local east, north and derived depth coordinates. The horizontal slice follows the query's depth-bin boundaries and shows (up to 250) accepted observations from the active comparison group. The evidence panel reports the full included count and the number plotted when the display limit applies. The axis is vertically exaggerated, and the box and cross-section represent the query bounds. Values appear at their measured float locations and derived depths. The display does not interpolate a continuous temperature field or infer seafloor depth.

## Exports and future collection types

CSV and ASCII TSV are packaged with `methods.json`. The NetCDF subset uses an `obs` axis and row coordinates for time, longitude, latitude and depth. It stores source indices and QC, and uses IEEE NaN for missing floating-point values. Units are kept per observation when they vary. `method_json` in the NetCDF global attributes holds reproducibility metadata. The API can export all matching rows or filter the export by profile, group and bin. The PNG uses the active depth-bin summary and carries its units and period labels. A JSON recipe identifies filters, revision and method.

Additional platforms can supply a typed observation adapter with platform ID, spatial geometry, acquisition time, independent vertical coordinates, measurement units and QC mapping. Moorings require time-bin sampling policy. Gliders require transect geometry. Satellite grids require pixel bounds and per-product spatial/temporal support before profile-style aggregations are exposed.

[Argo file guidance](https://argo.ucsd.edu/data/how-to-use-argo-files/) · [Argo data DOI](https://doi.org/10.17882/42182) · [TEOS-10 reference](https://www.teos-10.org/pubs/gsw/html/gsw_z_from_p.html)

## Research lab

Water column uses one matching Argo profile at a time with the active snapshot, QC policy and inclusive depth range. Each point is an accepted sample. The joint diagram requires the same profile ID, source level and pressure for temperature and practical salinity. The depth slider steps through samples, so equal slider steps can represent different distances. The endpoint comparison subtracts the shallowest paired values from the deepest paired values before rounding. It describes this profile alone. CSV includes accepted readings even when the other variable is missing. The error field carries the source uncertainty when supplied.

The sediment panel summarizes the published lithostratigraphy of Hole U1456A in the Arabian Sea. Boundaries are metres below the seafloor. Textures are schematic. This fixed example is independent of the map, time and Argo filters. See Pandey, Clift, Kulhanek and the Expedition 355 Scientists, [Site U1456, Lithostratigraphy](https://publications.iodp.org/proceedings/355/103/355_103.html).

## Reading the results

The Profile summary uses the first and last accepted depths in each displayed profile. The endpoint difference describes those samples only. Profile and Table show a review hint when consecutive temperature readings in the same profile on the displayed page differ by at least 10 °C within 5 m. This is an application display heuristic. It leaves Argo quality flags, statistics and exports unchanged. Daily heatmap cells use UTC dates and the same profile-weighted median as Compare. Selecting a cell restricts evidence, table rows and selected-row downloads to its UTC date and depth interval.
