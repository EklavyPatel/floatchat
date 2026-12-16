# Hackfinity27 release checks • 15 December 2026

This page updates the earlier [development report](REPORT.md). The public build targets a free-tier demonstration. Expert review and participant studies were waived. No external validation or adoption is claimed.

- [x] Compare upstream to the development baseline and preserve the newer cloud snapshot pointer.
- [x] Enable geographically bounded daily GDAC core and BGC selection, retain history and publication provenance.
- [x] Expose watch arrival counts, historical evidence and separate observation dates.
- [x] Evaluate six public Gemini requests with an independent NetCDF calculation.
- [x] Add CSV inspection, optional verified identities, NOAA comparison and a first-use guide.
- [x] Run offline regressions, mock authentication, local snapshot verification and responsive browser checks.
- [x] Confirm hosted readiness, scheduled workflow and the active data version following promotion.
- [ ] Exercise a confirmed user session with consent and connect persistent application storage before relying on project or alert retention.

## Hosted evidence

The [code release](https://github.com/EklavyPatel/floatchat/commit/665635b2e2bb937abef1643162030da0e18263fe) triggered a [successful refresh](https://github.com/EklavyPatel/floatchat/actions/runs/49540992533). The [snapshot commit](https://github.com/EklavyPatel/floatchat/commit/2369a37efa76f9ff8c3d6b58baec81ce84d1d50f) changed only the deployment pointer. The [Render website](https://floatchat-ocean.onrender.com/#start) served argo-dc35d4a9f040 with ready status and a successful catalog sync dated 2026-12-15 at 12:36 UTC. The separate Vercel upload still showed an earlier interface.

At this revision the API reported 446 profiles, 84 floats and 288,259 measurement records from July 2004 to December 2026. The newest sample was measured at 09:55 UTC on 15 December. Archive search found oxygen on five profiles, chlorophyll and backscatter on four each, nitrate on three and pH on two. These counts overlap.

For temperature from 0 to 500 m, OceanWatch assessed 335 bands and flagged 36 for review across the archive. The latest publication added 17 profiles in this window and zero newly flagged bands. This does not establish normal conditions. The comparison endpoint returned six pairs at the 100 m target. Production browser checks covered onboarding, the projects panel, search for South Pacific pH, a four-row public CSV sample and a dive from a surface pair to the 104.357 m observation. These checks do not validate sign-up, email delivery or retention.

## Try the release

Append these fragments to the app URL.

| Link | Task |
|---|---|
| #start | Choose a first investigation. |
| #search | Try oxygen, nitrate, pH, chlorophyll or backscatter. Check the location and date. Only a subset of floats carries those sensors. |
| #watch | Select the parameter and depth window. Use All observations to see readings without enough historical support. Compare measurement and first indexed dates. |
| #surface | Compare the NOAA OISST daily 0.25° analysis with individual measured temperatures. Six archived matches near 100 m are available locally. Each comes from the same UTC day, within 25 km and ±10 m or 5% of the requested depth, whichever is larger. Differences combine sampling and ocean variability. |
| #upload | Send a UTF-8 CSV containing depth_m, variable, value and unit to the API. Up to 130 kB and 3,000 readings in the browser. Optional QC flags are applied where present. Results are unverified row summaries. No file storage, automatic joining, Gemini or alert processing. Remove identifiers before uploading. |
| #projects | Export guest work before redeployment. Enable the account migration for persistent projects. |

## Measurements and reproduction

The offline regression command was `python -m pytest -q -m 'not browser and not live and not postgis'` with 75 passed, 13 deselected and a local NumPy binary compatibility warning. Run `node tests/bridge.test.cjs` and `node tests/languages.test.mjs` for the eight passing JavaScript checks. A separate browser run using intercepted local API responses exercised ten tabs at 1440, 768 and 390 pixels. It does not measure real users.

The [public pre-release capture](live-gemini.json) used snapshot argo-22ddbcc5154f. Six of six Gemini responses matched the requested plan, independent median within 0.00001 and source path. Median end-to-end latency was 6.169 seconds. This small, related set covers temperature and salinity on one Arabian Sea float in 2019. It does not establish general model accuracy or evaluate free-form explanations.

Run from the repository root with the scientific dependencies installed.

```sh
python -m scripts.live27 --capture docs/hackfinity27/live-gemini.json
# Spends up to six live provider requests on the public app
python -m scripts.live27 --output /tmp/live-gemini.json
```

The rerun stops on a provider fallback. The oracle independently reads adjusted values and flags from the archived source. Retain the revision and denominator with any published result.

## Operations and limits

The existing GitHub Actions job refreshes the private Supabase archive daily with a recovery schedule. Cloud defaults are ARGO_GLOBAL=1, ARGO_PILOT=1, ARGO_BGC_LIMIT=3, ARGO_BATCH_LIMIT=60. Sampling is sparse across nine bounded windows. No basin averages, guaranteed latency or complete archive are implied. Publication fails closed on incomplete input. Check the workflow if Health is stale. Review retention before reaching 400 source files, 250 MB or 4,000 profiles. A build restores and verifies the catalog, then includes any missing pinned source files. Existing archives without arrival timestamps use the prior publication time as a proxy. Restores do not resend notifications.

SUPABASE_PROJECT_REF and SUPABASE_PUBLISHABLE_KEY plus the [account migration](../ACCOUNTS.md) enable account login. Browser passwords go to the configured Supabase Auth host directly. The API validates access tokens against that project, requires email confirmation and uses the verified user identifier. The Vercel CSP pins this project's host. Update it when changing projects. Keep storage credentials server-side and the bucket private. Never sign in to the app using the archive operator accounts. Account registrations depend on provider settings. Guest and account projects are separate.

The free Render instance rebuilds SQLite. Guest projects, membership and rules may disappear on replacement. After migration, signed-in projects and alert rules use Supabase. Verify activation and test a confirmed session before demonstrating persistence. Do not promise external notification delivery. Use the deployment and recovery steps in the development report. No new paid infrastructure is required for the pilot. Provider quotas, future storage growth, email and always-on hosting may incur costs.
