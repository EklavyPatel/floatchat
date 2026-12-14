# Acceptance and delivery record

## International release on 14 December 2026

[Push run 49273077616](https://github.com/EklavyPatel/floatchat/actions/runs/49273077616) published argo-e134fa1a910a with 419 profiles, 66 floats and 234,524 stored measurements. Strict temperature filtering for July 2023 to 500 m returned 2,668 readings in seven profiles near Bermuda and 1,843 in six profiles near Hawaii. Each sample covered four floats. The regions are limited study windows. Avoid whole-basin interpretations.

The hosted story showed +2.697 °C at 0–25 m and +0.447 °C at 475–500 m. Production testing covered the new region comparison, restoring the previous result, the Gemini demo, the flagged sample at 484.564 m, a three-page PDF and the data handling notice. A separate browser test returned HTTP 503 for all three catalog attempts and checked the depth controls at 375 px with reduced motion. A standalone story test recorded zero network requests. No real cold-start guarantee follows from a simulated outage.

The default Python suite passed 61 tests, with 13 deselected. Four language and two gateway tests passed. Check GitHub Actions separately for schedule delivery.


## Phase 5 and 7 production checks on 14 December 2026

Snapshot `argo-172a3de5dccc` held 404 profiles from 57 floats. The July 2019 reference profile was screened at 20 sampled bands each for temperature and practical salinity. The uppermost temperature band matched nine earlier years and 12 floats. The 475–500 m band had a profile median of 12.632 °C against a historical median of 12.321 °C. The robust score of +3.55 crossed the exploratory review threshold. The 3D inspector opened at 484.564 m. No salinity band crossed the threshold. This result concerns one profile in a bounded archive. No adjustment was made for multiple comparisons.

A Gujarati comparison and Tamil follow-up both returned HTTP 200 with Gemini, retaining the six profiles and returning 239 temperature and 236 salinity readings. The deployed UI showed Gujarati, Tamil and Hindi findings and fit the 390 px mobile dialog. A two-page data report downloaded successfully. The default Python suite passed 58 tests with 13 deselected. Four language and speech tests and two gateway tests passed. Run `node tests/languages.test.mjs` and `node tests/bridge.test.cjs` for those checks.

Speech input and output events were simulated in the browser. No physical audio was captured or verified. For device acceptance, select each language, dictate a chart shortcut, verify the editable transcript, submit it, then choose Listen in Ocean scientist. Check that Stop and changing language halt playback. Denying microphone access should preserve typing. Browsers without a recognition interface disable Voice.

## Earlier production check on 14 December 2026

The Vercel site and Render backend served the Gemini research demo. A February and July 2019 Arabian Sea comparison to 500 m returned 239 accepted temperatures across six profiles from one float. The salinity follow-up returned 236 readings. Gemini also processed a chart. During the guided demo the selected 25–50 m medians were 25.211 °C and 28.261 °C. The observed difference of +3.050 °C cannot establish a regional trend. The same session downloaded a three-page PDF with HTTP 200.

The Supabase snapshot argo-7454cb1fa171 included 351 profiles from 36 floats with gaps between August 2005 and December 2026. The [historical checks](EXPEDITION.md#historical-questions) use that snapshot. Earlier no-data tests below refer to the local dataset.

Local verification included 57 passing Python tests, 13 deselected tests, two passing Node gateway tests and Docker Compose configuration validation. The public walkthrough was separate from the automated suite.


| SIH25040 outcome | Implementation | Verification |
| --- | --- | --- |
| Ingest and explore ocean observations | Bounded GDAC discovery and refresh, genuine offline archive, transactional SQLAlchemy import and Alembic revisions | Clean SQLite migrations, repeat import, revised record replacement and corrupt-input preservation passed. Six values and their QC and pressure fields were checked across two original profiles. Live GDAC mirror access was blocked by DNS. |
| Understand natural language with data context | Structured plans, area confirmation, retained analysis context and deterministic fallback | 25 planner variants, a fake model, a model timeout, an explicit 2023 no-data query and a session-preserving salinity follow-up passed. A real OpenAI request requires credentials and connectivity. |
| Retrieve and execute scientific tools | Revision-scoped Chroma integration, attributed definitions and bounded MCP stdio/HTTP tools | The actual stdio JSON-RPC handshake, tool discovery, invalid arguments and analysis calls passed. The optional Chroma collection and hosted MCP SDK transport require a live integration run. |
| Visualize and compare profiles | Offline map, editable selection, float positions and tracks, depth profiles, two-period or area comparisons, time section and paged evidence | Browser interaction passed at 1440×900, 1024×768 and 390×844 using captured API responses. The rehearsal included chart-bin evidence, keyboard submission, pagination, inland no-data and restoring the previous analysis. Numeric tests covered geometry edges, UTC boundaries, modal QC, unequal sampling, sparse bins, nearest distinct floats and session recovery. |
| Support BGC variables | Registry and per-parameter raw/adjusted/QC policy | Adjusted oxygen and BGC unavailability passed with a separate labelled fixture. Genuine adjusted BGC data is absent from the bundled archive. |
| Export reproducible results | CSV/TSV with methods, NetCDF subset, PNG, comparison bins and recipe import | Reopened ZIP and NetCDF files and compared all result values, coordinates, counts and QC in the tested comparison. Recipe restoration and missing revisions passed. The NetCDF test used SciPy. |
| Prepare local and public deployment | Docker Compose, PostGIS schema and GiST index, role separation, Caddy proxy, TLS overlay and backup instructions | Clean pinned Python environment installation and both Compose configurations passed. Runtime Docker, PostGIS and reverse-proxy tests require daemon access. The development sandbox also denied local server socket bind. |

The updated local science and API suite passed **43 tests**. A separate three-turn run used all three demo prompts against the genuine snapshot through MCP. The depth-over-time endpoint returned 118 nonempty cells.

## 3D workspace verification

Playwright exercised the WebGL globe with the NASA image and replayed responses captured from the real in-process Argo API. The check covered keyboard rotation, world and regional views, 3D/2D switching, applied coordinates, 3D slice selection, source profile drill-down, a selected-region salinity question and an inland zero-match result. Layout checks passed at 1440×900, 1024×768 and 390×844. A separate numerical check verified 15 projection/inverse round trips and horizon rejection.

A clean local-folder import also passed using a genuine 51-profile NetCDF file under a nested `dac/` path. Six observations matched the source file, and demo startup preserved the imported revision.

An optional server-backed browser run still requires permission to bind a local port. The standalone 3D browser suite can be run with `make e2e` from a regular terminal.

## Observed timings

The Ubuntu development machine used SQLite, the genuine 295-profile archive and in-process ASGI transport. Each measurement is the median of five requests. Conversation timing includes creation of the internal stdio MCP process. Browser rendering, reverse-proxy overhead and external provider latency are outside these measurements.

| Operation | Profiles | Accepted readings | Median | Maximum |
| --- | ---: | ---: | ---: | ---: |
| February temperature search | 3 | 122 | 178.4 ms | 283.5 ms |
| February and July comparison | 6 | 239 | 246.6 ms | 587.4 ms |
| Limited-mode comparison via MCP | 6 | 239 | 1,024.8 ms | 1,216.8 ms |

`.venv/bin/python -m scripts.benchmark` repeats the measurement. The checked-in browser suite can run against the Compose URL with `FLOATCHAT_TEST_URL=http://localhost:8080 make e2e`. Local installation and numerical checks use SQLite and require no model key.

### Presentation workspace

In a browser connected to the running local API, checked the guided tour on desktop and at 390 px, the expanded map and Escape, projection switching, keyboard tab navigation, coordinate selection, depth slice evidence, practical salinity follow-up, dark mode and a NetCDF download. The demo returned 239 temperature readings. The salinity cards reported 36.411 and 36.582 on PSS-78 at 0–25 m with limited coverage. These are sample medians for the selected profiles.
