# 90-second FloatChat demonstration

Use the cached genuine Argo snapshot from `make demo`. Start at a freshly opened workspace. Limited mode is sufficient for the full sequence.

| Time | Action and narration |
| --- | --- |
| 0–12 s | Click the Arabian Sea cluster, choose a profile, then open its NetCDF source. “The file keeps the original profile and level indices, adjusted conditions and quality flags. FloatChat keeps that provenance attached.” |
| 12–32 s | Choose **Draw area**. Draw around the visible Arabian Sea observations, with the population around 62°E to 68°E and 12°N to 20°N. Apply the area. Ask “Compare temperature here in February 2019 and July 2019 to 500 m.” The two dates and the region stay visible. |
| 32–53 s | Open a depth-bin marker. Show the contributor list and the profile inspector. “The open markers flag sparse coverage. These two periods are sampled by the same float, so the app suppresses a numerical B-minus-A comparison.” |
| 53–68 s | Ask “Now show salinity for the same area.” Point to the unchanged dates and polygon, and the updated variable and units. |
| 68–80 s | Open **Coordinates** and enter west 76, south 20, east 79, north 22. Preview and apply. The exact inland selection returns no observations. |
| 80–90 s | Click **Restore previous**, then **Export → NetCDF subset**. “The subset can be reopened with its source IDs, units and the same filters.” |

The explicit January/July 2023 scenario demonstrates an honest no-data answer on this archive. A fresh GDAC import can support it if source coverage is verified.
