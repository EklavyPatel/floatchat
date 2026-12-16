# FloatChat milestone checklist

## Hackfinity27 release

See [release checklist and measurements](docs/hackfinity27/RELEASE.md) for hosted feature scope and remaining gates.

## Hackfinity27 local development

- [x] Audited the source, stored the [plan](docs/hackfinity27/PLAN.md) and isolated local changes.
- [x] Built and verified the 316-profile pilot, watch screens, alert controls and independent reference calculations.
- [x] Exercised permission gates, scheduled selection logic, mocked delivery, bounded investigation, PDF and recipe replay.
- [x] Measured local concurrent performance, inspected seven research tabs and checked the archived X-Ray example.
- [x] Prepared the [24-item status and deployment report](docs/hackfinity27/REPORT.md) and [speaker pack](docs/hackfinity27/DEMO.md).
- [ ] Validate PostgreSQL roles, shared storage, scheduled online BGC ingestion and delivery in staging.
- [ ] Complete dependency scans and device accessibility testing. Human studies waived. See release notes for the live provider sample.
- [x] Obtain approval for GitHub publication and production promotion after checks.

## Earlier international demo

- [x] Verified the cloud import and public query for both July 2023 pilot regions.
- [x] Tested the cinematic story on desktop and mobile, with three simulated catalog failures and with a standalone offline file.
- [x] Checked the hosted data explanation, keyboard depth control, Gemini research note and PDF export.
- [x] Prepared a local captioned demo reel and a [classroom protocol](docs/hackathon/Trial.md).
- [ ] Confirm a GitHub schedule event. The push workflow passed. The backup schedule uses the same scheduler.
- [ ] Run independent expert review, real-user timing and physical voice testing.

## Original milestones

- [x] **A · Data foundation.** Versioned migrations, bounded Argo import, immutable source manifest, 295 genuine Indian Ocean profiles, profile API and six verified raw-source indices.
- [x] **B · Interactive explorer.** Offline map, editable geographic and scientific filters, float tracks, inspected readings, server paging and reproducible exports.
- [x] **C · Conversational analysis in local mode.** Typed plans, contextual follow-ups, clarification, validated queries, private MCP discovery and execution, local attributed retrieval and tested model fallback.
- [x] **D · Scientific comparison.** Period and region comparisons, individual profile overlays, depth/time and contributing evidence. Adjusted BGC policy verified on the separate fixture. No adjusted BGC records occur in the cached genuine files.
- [x] **E · Local delivery checks.** Clean dependency installation, fresh SQLite import and automated tests, Playwright interaction using captured API responses, export round-trip checks, Compose configuration validation and a demo script.
- [x] **F · Interactive globe and 3D region.** Local NASA imagery, perspective globe navigation, geographic selections, horizontal depth slices and reading evidence.
- [x] **G · Refresh and deployment fixes.** Verified mirror routing, adjusted BGC selection, published-snapshot preservation, PostgreSQL health checks and isolated test startup.
- [x] **H · Startup recovery.** Revalidate frontend assets and show a retry button for startup failures. Tested recovery from a blocked map module with recorded API responses.
- [x] **I · Research lab.** Link water profiles, temperature–salinity diagrams, sediment core evidence and downloads.
- [x] **J · Readable results.** Explain the five data views and trace daily chart selections through evidence and exports.
- [x] **K · Automatic GDAC updates.** Retain archived observations, add bounded recent and historical imports, and show coverage by month.
- [x] **L · Dark mode.** Theme controls, charts and mobile verification.
- [x] **M · Demo workspace.** Globe controls, assistant, result layouts, presentation view and responsive checks.
- [x] **N · Production data.** Verified Supabase snapshot argo-7454cb1fa171 on Render, including the January and July 2023 Arabian Sea and March 2023 equatorial searches.
- [x] **O · Gemini.** Verified live planning, salinity follow-up, chart interpretation and server-validated research notes.
- [x] **P · Research demo.** Verified the Vercel demo with Ocean X-Ray, Ocean scientist and a three-page PDF. See [verification](docs/VERIFICATION.md).
- [x] **Phase 5 · Historical screening.** Published 2004–2018 matching samples. Verified all 20 temperature and salinity bands for the latest demo profile. Confirmed the flagged temperature band opens its original reading in Ocean X-Ray.
- [x] **Phase 7 · Languages and presentation.** English, Hindi, Gujarati and Tamil commands and measured summaries. Verified a live Gujarati comparison with a Tamil follow-up and checked mobile summary layout.
- [x] **Phase 7 · Voice controls.** Tested standard and prefixed recognition interfaces, review before sending, denied access, missing voices, language selection and cancellation with simulated speech interfaces.
- [ ] **Device verification.** Check actual microphone recognition and audible output on physical devices across browsers. The connected headless browser has no installed speech voices.
- [ ] **Optional integrations.** OpenAI remains untested. Chroma and the private HTTP MCP stack require the integration image and model cache. Docker daemon access was denied in this environment, leaving live PostGIS and proxy checks open.
- [x] **Remote dataset refresh.** The first GitHub Actions import verified 18 additional GDAC files. This core selection does not establish adjusted BGC or complete 2023 coverage.

The frontend uses local JavaScript, WebGL globe imagery and SVG charts and overlays. The offline persistence mode uses SQLite, classic NetCDF uses SciPy, and the offline depth formula is checked against TEOS-10 reference output. The [verification record](docs/VERIFICATION.md) describes verified and pending modes.

## Research and hosting release
- [x] N · Deploy Render and Vercel. Browser checks covered the globe, 239 temperature readings, 236 salinity readings and CSV ZIP download.
- [x] Prepare optional daily GDAC refresh, private Supabase catalog and Storage restore. The storage tests cover simulated HTTP access, retries, checksum failures and failed publication.
- [x] Publish release 9d6071d on GitHub main and verify that Render starts a build.
- [x] Create the private bucket and catalog, enforce access policies and verify [the first automatic publication](https://github.com/EklavyPatel/floatchat/actions/runs/49112456151).
- [ ] Link the directly deployed Vercel frontend to GitHub for frontend changes. See [hosting](docs/HOSTING.md).
- [x] O · Time Machine playback and linked evidence on Vercel. Verified the 12 Feb 2019 surface band against 11 measurements from WMO 2902269.
- [x] Ocean X-Ray, rotating profile playback, observed float tracks and cached NOAA context.
- [x] P · Scientific briefing, indicator coverage, historical comparison and anomaly screening.
- [x] Q · Downloadable research PDF and source citations.
- [x] R · Student and presentation views, Hindi shortcuts and summaries, browser speech controls and mobile layout.
- [ ] Verify physical microphone capture and Hindi voice output on the demo device. Voice availability depends on the browser.
- [x] [Demo walkthrough](docs/EXPEDITION.md). Verified production PDF download, seabed view, track replay, speech controls, Hindi salinity follow-up and the insufficient-baseline state.

## Searchable user documentation

- [x] Check the Guide, research tabs, first-use flow and existing archive search.
- [x] Add plain-language topics, measurement definitions, real examples and troubleshooting.
- [x] Add searchable Docs, contextual help, keyboard navigation and shortcuts into the workspace.
- [x] Verify desktop, mobile, offline help, search relevance and existing flows.
- [x] Publish the tested release and verify Render.

[Open the 33 guides](https://floatchat-ocean.onrender.com/#docs) · [Code release](https://github.com/EklavyPatel/floatchat/commit/54129601bda845ca1568e8af52281662a5280c17)

On 15 December 2026 the hosted app returned ready with archive argo-dc35d4a9f040. In the browser, an oxygen search opened the measurement guide and then Find BGC data. Contextual help, the phone layout and the OceanWatch guide also passed. The offline regression run passed 75 Python tests with 13 optional tests deselected and a NumPy compatibility warning. The JavaScript suites passed 13 tests. Local browser checks covered all articles at 320, 390, 768 and 1440 px using intercepted API responses. The article text is currently in English.

## Guest access and persistent accounts

- [x] Audit identity, guest keys, project permissions, ingestion and deployment credentials.
- [x] Create private Supabase tables and scoped operations for verified users and the existing archive writer.
- [x] Keep guest access independent of account storage. Add personal defaults and private projects.
- [x] Match saved rules to newly published profiles with retry and cooldown protection.
- [x] Test SQL permissions, restart behavior, worker retries, guest regression and browser navigation.
- [ ] Publish after checks and verify the hosted app.
- [ ] Apply the approved migration, verify cloud readiness and confirm private storage with a consenting test user.

See [account operations](docs/ACCOUNTS.md). The SQL suite ran on disposable PostgreSQL with a stub Auth schema. Browser checks used intercepted account responses at 320, 390 and 1440 pixels. A successful simulated login does not establish hosted persistence.
