# Ocean X-Ray demo and methods

## A 90-second walkthrough

1. **0–15 seconds**. Choose **Run research demo** on the globe. Wait for the research note status in Ocean X-Ray. Highlight the date range and the February and July 2019 chips. These six profiles come from one float.
2. **15–35 seconds**. Choose Ocean X-Ray → Present → Dive. Pause at a level and change Temperature to Salinity. The level slider follows actual samples from a full profile. Selecting the zero-metre temperature in the first profile reveals a value that warrants review even though its QC flag is good.
3. **35–50 seconds**. Drag to rotate and choose Show seabed. Point out the gap between the cast and the independent relief grid. No Argo measurements are filled in below the final sample.
4. **50–70 seconds**. Choose Ocean scientist. Discuss the 0–25 m median difference and why a single float cannot establish a regional trend. Switch Student mode off to see the historical screening method. Try the Hindi summary.
5. **70–90 seconds**. Download Research PDF. Close the explorer and choose Latest to see recent coverage. Open a new profile to check whether satellite context is available. Restore previous returns to the demo.

## Historical questions

For snapshot `argo-7454cb1fa171`, Arabian Sea temperature in January and July 2023 returned 1,693 readings from eight profiles and 1,362 from six profiles respectively. Equatorial Indian Ocean salinity in March 2023 returned 500 readings from two profiles. These are samples at different depths and positions. Compare matching depth bands and check the float counts before interpreting changes. Later refreshes may change the counts.

## Scope

Ocean X-Ray lists profiles contributing to the active result. It opens all accepted depths of a single profile using the active QC rule. The vertical axis is derived depth. Marker color and horizontal displacement encode the value normalized to the selected cast. The square through the selected point marks depth only. Track playback connects successive reported positions and splits gaps exceeding 45 days. Neither animation reconstructs an underwater path.

The scientific brief and PDF cover the **whole active analysis**. The two-period comparison uses the shallowest shared band. A single-period brief reports the shallowest and deepest accepted bands. Differences in sparse groups are descriptive. Context is drawn from fixed scientific explanations. The optional provider can select a teaching focus through Explain chart. No model is needed to compute the numbers or produce the report.

The historical screen uses the latest contributing profile and its shallowest occupied bin. It looks beyond the selected area for QC-compatible samples of the same variable and unit within 150 km in the same calendar month of strictly earlier years. Each historical profile contributes its median, then each year contributes one median. Review requires at least five years, three historical floats and nonzero median absolute deviation. The exploratory threshold is 3.5 scaled deviations. An insufficient baseline cannot be interpreted as normal conditions. This check is independent of the within-profile temperature jump warning.

## NOAA context

[Cached context](../apps/web/assets/noaa.json) was retrieved on 13 December 2026 from NOAA CoastWatch ERDDAP for ten profile IDs. It is separate from the daily Argo import.

- [ETOPO1](https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180.html) supplies altitude in metres. The 11 × 11 array starts at origin (latitude, longitude) and advances east then north in 0.2° steps. The query uses ±1° about the cast with stride 12 on both axes. The central node is the nearest grid estimate. Terrain is vertically exaggerated.
- [NOAA OISST v2.1](https://www.ncei.noaa.gov/products/optimum-interpolation-sst) is a gridded satellite and in-water analysis. Six 2019 observations have same-day surface matches. Four December 2026 profiles had no matching response during retrieval. [Example query](https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg_LonPM180.csv?sst%5B(2019-02-02T12:00:00Z)%5D%5B(0)%5D%5B(15.501)%5D%5B(64.722)%5D). No replacement date is used.
- [Argo observations](https://doi.org/10.17882/42182), [depth conversion](https://www.teos-10.org/pubs/gsw/html/gsw_z_from_p.html), [NOAA temperature context](https://oceanservice.noaa.gov/facts/coldocean.html).

Hindi shortcuts apply to the current selection. Try “लवणता दिखाओ”, “तापमान दिखाओ”, “दबाव दिखाओ” and “चार्ट समझाओ”. Browser speech recognition may transmit audio to the browser provider. Voice is opt-in and needs browser support and microphone permission. Reading aloud requires an installed voice for the selected language.
