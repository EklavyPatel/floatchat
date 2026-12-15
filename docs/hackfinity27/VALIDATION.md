# Scientific review package

## One reproducible study

Start with [the study PDF](offline/historical-comparison.pdf), [exact filters](offline/comparison-recipe.json) and [the historical screen with individual source paths](offline/historical-screen.json). Rebuild with the [run instructions](REPORT.md). For the displayed 0–25 m band, three February 2019 profiles and three July profiles of WMO 2902269 gave medians of 25.550 and 28.247 °C. Their difference was +2.697 °C. This is a comparison of samples from one drifting float across different months. Calling it a regional warming trend would be misleading.

Investigate the same float on 22 July 2019, at 15.541° N, 62.227° E. One accepted reading in the 475–500 m band was 12.632 °C. The baseline from nine earlier Julys was 12.3215 °C. The departure was +0.3105 °C and the robust score was +3.5466. Leave-one-year-out reference medians ranged from 12.31525 to 12.346625 °C. The score just exceeds the review threshold. Its size depends on the reference spread. This single measurement cannot establish a persistent event, cause or hazard.

For a quick biogeochemical example, open the local website with the fragment `#bgc` or choose **Research lab → Find BGC data**. Choose **South Pacific · 2016-01-20 → Open at 31.34 m**. The browser opens level 19 from cycle 100 of float 5904395. At that level all five BGC variables pass QC. Temperature and practical salinity are sampled separately. Use the depth jump for those fields. **Download profile CSV** saves all accepted variables in the displayed profile and depth range. [Accepted BGC readings from the three pilot profiles](offline/bgc-accepted.csv) are also available offline.

For a second study ask “Show nitrate in South Pacific in January 2016”. Inspect WMO 5904395, cycle 100. Check accepted oxygen, chlorophyll-a, nitrate, total-scale in situ pH and backscatter at 700 nm in the NetCDF. The archive contains too little history for a BGC trend or calibrated BGC alerts. A no-baseline result is expected.

## Data and method

- [Argo data DOI](https://doi.org/10.17882/42182), [GDAC profile files](https://data-argo.ifremer.fr/dac/), [Argo file guidance](https://argo.ucsd.edu/data/how-to-use-argo-files/), [pinned checksums](../../data/pilot/manifest.json) and [original BGC example](https://data-argo.ifremer.fr/dac/aoml/5904395/profiles/SD5904395_100.nc). Core and synthetic-profile products have independent grids. The GDAC synthetic-profile product aligns observed variables. Generated test data are isolated. Physical fields are removed from a matching synthetic product when a core cycle already supplies them.
- Use QC 1 for time, position, selected pressure and variable. R uses raw fields for core parameters. A and D use adjusted values. BGC requires a known A or D parameter mode and compatible declared units. No substitution for a missing adjusted field. Reject nonfinite data, negative pressure and incompatible units. Practical salinity uses PSS-78. Oxygen and nitrate use µmol/kg, chlorophyll-a mg/m³, optical backscatter m⁻¹ and temperature °C.
- Pressure in dbar and latitude feed GSW z_from_p or the bundled TEOS-10 polynomial approximation. Depth is positive down. UTC intervals exclude the end date. The interactive filter accepts its final depth edge. The monitoring calculation uses fixed 25 m bands with an exclusive upper edge. Values exactly on a boundary can therefore differ when reopening a single band. Geography uses point-in-polygon or a great-circle radius. Rectangular study windows overlap and leave large unsampled areas. No interpolation or ocean-volume weighting.
- OceanWatch takes the median inside each profile band, then the median across matching profiles for each earlier year. Use the same parameter, calendar month and band within 150 km. Require five earlier years, three distinct historical float IDs and non-negligible spread. Divide the departure from the median of annual medians by 1.4826 times the median absolute deviation. Use absolute scores of 3.5 for review and 5 for high. The existing Scientist report merges both into review. These are exploratory thresholds. Magnitude does not imply significance or probability.
- A profile can be a separate sampling scheme in a shared cycle. The 2017 example includes two schemes of WMO 2902199. Samples may be correlated. Water masses, drift, unequal year coverage and sensor uncertainty limit interpretation. Sensitivity to year removal is not a confidence interval. No multiple-testing correction, independent false-positive calibration or sustained-event definition is applied. Absolute threshold rules work without a seasonal reference. Departure and score rules require a usable baseline.
- Health shows monthly medians of available band medians per profile. Its activity count is relative to the current date, across all windows. In the default 0–500 m temperature view, 235 bands were assessable and 28 met a review threshold across nine profiles. A flag is a prompt to inspect evidence. Coverage at any supported depth was 316 temperature profiles, 311 salinity, three oxygen, two each for chlorophyll, nitrate and backscatter, one pH. Source dates span July 2004 to April 2024 with extensive gaps.
- [NOAA OISST](https://www.ncei.noaa.gov/products/optimum-interpolation-sst) is a daily 0.25° gridded blended surface analysis. See the [public ERDDAP distribution and license metadata](https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg_LonPM180.html) and [sampling details](../EXPEDITION.md). This pilot reuses attributed public grid samples without an API key. The ERDDAP dataset metadata permits redistribution and use, subject to its stated restrictions and warranty disclaimer. Preserve metadata and attribution. Same-day proximity does not equate a grid cell with a point measurement at depth.
- [NOAA February announcement](https://www.climate.gov/news-features/blogs/enso/february-2019-enso-update-el-ni%C3%B1o-conditions-are-here) and [August return to neutral](https://www.climate.gov/news-features/blogs/enso/august-2019-el-ni%C3%B1o-update-stick-fork-it) define advisory months for three six-month windows. These dates do not attribute local observations to ENSO.

## Measured evaluation

Run `python -m scripts.validate27` after loading the pinned pilot. [All 170 questions, expected results, actual results and timings](benchmark.json). The local planner and analysis functions are called directly. Numerical references use a separate SciPy reader, independent UNESCO pressure approximation and NumPy profile medians. The screen oracle uses netCDF4, spherical cosine distance and annual NumPy calculations. The reference does not call the production parser, query or detector. Cases are intentionally correlated and use familiar development examples. No blinded reviewer has assessed them.

| Check | Observed | Interpretation |
|---|---:|---|
|Numerical agreement|120/120|One float, two variables, three months, twenty depth intervals, absolute tolerance 0.00001|
|Plan fields|153/153|120 numerical requests, 25 existing planner fixtures, five BGC and three two-region cases. Scored fields vary per case.|
|Scientific consistency proxy|120/120|Matching plan, number, profile count and reference file|
|Citation proxy|120/120|Expected NetCDF source path present. Does not grade generated prose.|
|Refusal controls|8/8|Unsupported requests and obvious injection phrases|
|Ungrounded action proxy|0/8|No executable plan for those eight controls|
|Multilingual consistency|8/8|Temperature and salinity terms across English, Hindi, Gujarati and Tamil|
|Historical calculation|1/1|Review score reproduced to 0.000001|
|Median numerical case latency|24.19 ms|Planner plus local calculation. No HTTP or model latency.|

These overlapping checks cannot be added into an overall score. Live Gemini numerical accuracy, scientific correctness of novel prose, citation fidelity and hallucination rate remain unmeasured. The independent screen comparison exercises the detector directly. A generated language answer to that question has not been graded.

## Questions for an oceanographer

1. Should the comparison use density surfaces, regional stratification or separate seasons for this water mass?
2. How should secondary sampling schemes and repeated cycles of one float be weighted? How many independent years are sufficient?
3. Which parameter-specific uncertainty floors, adjustments and BGC quality flags are defensible for operational use?
4. Would the signal survive a different spatial radius, withholding each float, a matched climatology and correction for multiple tests?
5. What independent products or measurements should be required before promoting a screen to a research alert?

Record reviewer name, date, conflicts, reviewed snapshot and requested corrections only after consent and actual review.
