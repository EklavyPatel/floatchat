# FloatChat for Hackfinity27

**Local research pilot • 15 December 2026 • branch hackfinity27-dev**

This document records the initial local audit. See [release notes](RELEASE.md) for the subsequent implementation, checks and hosted limitations.

[Initial audit and milestones](PLAN.md) · [Methods and benchmark](VALIDATION.md) · [Security review](SECURITY.md) · [Performance](PERFORMANCE.md) · [Pitch and demo](DEMO.md) · [Historical PDF](offline/historical-comparison.pdf)

## Run the verified demonstration

From the **development copy** in this workspace use the existing parent environment. Its local database has been prepared.

```bash
cd /home/hp/FLOWCHART/hackfinity27-dev
export PATH="$PWD/../.venv/bin:$PATH"
python -m scripts.diagnose27
python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8050
```

Open http://127.0.0.1:8050/#watch then choose **Demo**. Stop another process on this port or use 8051 if necessary. The development runner restricts local sockets, so API checks here used in-process transports. No credentials are needed for offline mode.

### Search mode

Choose **Search** beside Filters, press **Ctrl+K** or **⌘+K**, or open http://127.0.0.1:8050/#search. Combine keywords such as `pH South Pacific`, `salinity Arabian Sea July 2019`, `oxygen nitrate`, `5904395` or `2016-01-20`. The optional parameter filter adds another required measurement. Search checks all dates and depths in the current snapshot with the active quality policy. Opening a result changes the active filters and jumps to the exact sample in the Research lab. Use **Restore previous** to return to the preceding analysis.

**Search all** checks all supported variables through GET /api/v1/find. **Find BGC data** limits the search to biogeochemical measurements through GET /api/v1/bgc. Both accept q, parameter, snapshot, qc and offset, returning 20 profiles per page. A result prioritizes the greatest number of accepted variables at the same level and pressure, then the shallowest such sample. The two modes can therefore open the same float at different depths. Search is a keyword lookup over the local archive. It does not contact an AI provider. The first query builds a per-process index, cached separately by snapshot, QC and scope.

For a fresh checkout, install the local dependencies with the same Python 3.14 series used for development. Use a new database path and keep the sample directories intact. Avoid inheriting production database, AI or MCP variables. Run these commands from the development project root.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
unset INGEST_DATABASE_URL READ_DATABASE_URL ANALYSIS_DATABASE_URL GEMINI_API_KEY OPENAI_API_KEY MCP_ENDPOINT
export DATABASE_URL=sqlite:///data/hackfinity-pilot.db
python -m alembic upgrade head
python -m pipelines.argo.pilot
python -m pipelines.argo.pipeline verify
python -m scripts.demo27
python -m scripts.validate27
python -m pytest -q -m 'not browser and not postgis and not live'
node tests/bridge.test.cjs
node tests/languages.test.mjs
```

For reproducibility use an empty database. The pilot retains prior real sources if a DB exists. The fixed demonstration and validation scripts target revision `argo-47685d35cabb`. A fresh reconstruction produced this same ID with 316 profiles, 21 floats and 129,587 stored parameter-level records, including pressure and records before QC. The latest measurement was 18 April 2024. No continuous global stream is claimed. The local pilot occupies about 81 MiB in a new SQLite DB and 5.4 MiB of source files. Keeping the original 295-profile revision as well uses about 143 MiB for SQLite.

## Implementation checklist

| # | State | Delivered and outstanding |
|---|---|---|
|1 OceanWatch|Implemented locally|Transactional seasonal screening, archive ledger, evidence, map, timeline, filters, bounded explanatory choices, X-Ray and assistant handoff. No live cloud test.|
|2 Alerts|Partial|English template or typed rules, named or drawn areas, signed thresholds, priority, cooldown, inbox, edit/pause/delete. Operator email and Telegram transports tested with mocks. No multi-user address verification.|
|3 BGC|Implemented locally|Five measured BGC variables, pinned original files, parameter QC, units, query, chart, report and screening. Sparse samples preclude most comparisons.|
|4 Global coverage|Partial|Indian, South Pacific, North Atlantic, Southern and Arctic examples. Capped regional BGC selection. Sampling windows cannot represent whole oceans. Online refresh unverified.|
|5 Evaluation|Partial|170 measured cases including 120 independent numerical references. No blinded adjudication or live generative accuracy.|
|6 Validation|Partial|Unit and QC gates, depth reference cross-checks, yearly weights, MAD and sensitivity. External calibration remains.|
|7 Projects|Partial|Private browser identities, owner/editor/viewer, invitations, notes, optional transcripts, map and chart filters, band bookmarks, JSON archive, per-investigation PDF. No recoverable accounts, project PDF or exact camera replay.|
|8 Agent|Partial|One bounded plan and MCP query, local analysis, historical screening, chart, suggested follow-up, PDF and recipe. Cancellation stops waiting, an in-flight worker may finish. No unrestricted iterative agent.|
|9 Health|Implemented locally|Monthly observed medians and counts, coverage, recent activity and flags. No composite score or inferred basin trend.|
|10 Satellite|Partial|Existing NOAA context exposed alongside profiles, six same-day matches in the cached example. No continuous satellite ingestion.|
|11 Events|Partial|One referenced 2019 advisory window, before/during/after retrieval. No general event catalog.|
|12 Suggestions|Partial|Data-driven adjacent-depth and same-band parameter choices, additional checks from agent. No browsing-history profiling.|
|13 Optimization|Partial|Shared bounded result cache, indexes, lazy research module, paged markers. Historical processing still rebuilds a snapshot. WebGL frame timings unmeasured.|
|14 Load|Measured locally|Four clients, offline provider. Hosted and sustained capacity unknown.|
|15 Accessibility|Partial|Desktop, tablet, phone, focus and keyboard checks. No complete assistive technology, translation, voice or hardware certification.|
|16 Transparency|Implemented locally|Health and catalog read counters, coverage, latest data, version, attempted and successful local sync. Missing runner status shown as unknown.|
|17 Operations|Partial|Local diagnostics, failure logging, database errors, fallback, health endpoints and delivery status. No centralized alerting.|
|18 Security|Partial|Application permissions and role migrations, child environment, body limits. PostgreSQL roles, CVE scanning and independent review remain.|
|19 Expert review|Prepared|Methods, example, evidence and questions in VALIDATION. No review or endorsement obtained.|
|20 Guided demo|Implemented locally|Eight actions for a historical run. Return through OceanWatch → Demo after leaving the dialog.|
|21 Impact|Measured locally|API workflow timing, completion and scientific checks. No adoption, human time savings or competition ranking.|
|22 Architecture|Documented|Diagrams, schema, environment and release gates below.|
|23 Backup|Prepared|Standalone story, generated study, matching recipe and historical evidence. No backup service deployed.|
|24 Presentation|Prepared|Timed two-speaker pitch, demo, recovery and Q&A. No invented user or reviewer statements.|

## Architecture and operations

```mermaid
flowchart LR
  GDAC[Argo GDAC or pinned NetCDF] --> I[Bounded index selection and checksum validation]
  I --> Q[Per-parameter mode and QC]
  Q --> S[Versioned SQL snapshot]
  Q --> W[Python seasonal screening]
  W --> S
  W --> R[Private rule evaluation]
  R --> A[Deduplicated inbox]
  A --> D[Optional operator relay]
  S --> API[FastAPI]
  API --> UI[Globe, X-Ray and OceanWatch]
  API --> P[Projects and permissions]
  API --> C[Typed planner]
  C --> M[Read-only MCP tools]
  M --> S
  API --> G[Optional Gemini selection]
  API --> E[Charts, PDF, NetCDF and recipes]
```

```mermaid
sequenceDiagram
  participant J as Scheduled worker
  participant DB as Shared database
  participant U as Browser
  U->>DB: Validated rule via API
  J->>J: Verify files and select QC readings
  J->>DB: Begin publication, check parent revision
  J->>DB: Store screened bands with measured and indexed times
  J->>DB: Check new records, thresholds and cooldown
  J->>DB: Commit revision and notifications together
  U->>DB: Read private inbox via API
  J->>J: Claim eligible external deliveries after commit
```

The original tables hold snapshot manifests, files, floats, profiles, levels, measurements, retrieval and temporary analyses. Migration 0003 widens variable names and adds a spatial/time index. `ocean_screens` uses revision, profile and parameter as its key. JSON stores band values, evidence and method. `watch_rules` and `watch_alerts` use hashed owners. `research_projects`, `research_members` and `research_items` link private projects to access roles and versioned investigations. The MCP client discovers tools, applies a timeout and invokes named read-only tools such as find_profiles or compare_profiles. The API computes results against the validated filters. Gemini can choose an evidence focus. Python supplies the measurements and interpretation guardrails.

## Deployment readiness

**Hold production.** Keep the existing Vercel frontend, Render API and Supabase source storage unless staging evidence requires a change. The current GitHub workflow schedules 09:07 IST and a recovery check at 16:47 IST on main. Its publication path can commit a deployment pointer. It was neither run nor changed for this review. A scheduled configuration does not prove a completed run. The private object archive and deployment pointer alone cannot persist local research state.

1. Back up the database and archive. Create a disposable PostGIS database and the three service roles in deploy/init-db.sh before migration. Validate 0003 against both empty and populated staging databases. Rollback requires restoring a backup. Reingest identical files once to backfill screens on existing revisions without notifying.
2. Place reader, ingest and session credentials on the **same durable database**, each with only the relevant role. Run a single writer with persistent source cache, manifests and status. For a controlled staging test run `python -m pipelines.argo.sync --since 2021` once. The `--watch` option repeats daily. Do not run a second independent writer alongside the publication workflow. The cloud restore path processes the archive but does not deliver the local operator queue.
3. In a private staging deployment, point the web bridge and health rewrites at the staging API. The existing bridge hardcodes the public backend. Do not connect a development frontend to live data services accidentally. Serve the combined app directly for the simplest local test. Verify /health/live, /health/ready, /api/v1/catalog and /api/v1/watch, then a private project, a fresh ingest and an inbox event across restarts.
4. Confirm retention, monitoring, secrets, backups, quotas and authentication. Validate live GDAC, a controlled provider trial and real devices before seeking separate approval for publishing.

| Environment | Purpose |
|---|---|
|None for the local demo|Default SQLite and limited planner. Set DATABASE_URL for isolation.|
|DATA_DIR, ARGO_PILOT=1, ARGO_BATCH_LIMIT, ARGO_BGC_LIMIT|Sync path, optional pins, core file cap 1–80 (default 60), optional BGC candidates 0–9 (default 0). Index download and disk reserve still required.|
|READ_DATABASE_URL, INGEST_DATABASE_URL, ANALYSIS_DATABASE_URL|Separate database service credentials. Use DATABASE_URL for migration owner in an isolated migration job.|
|APP_ORIGIN, SECURE_COOKIE=1|Exact origin as seen at the API and HTTPS cookies. The Vercel bridge supplies upstream origin.|
|GEMINI_API_KEY, GEMINI_MODEL or OPENAI_API_KEY|Optional server-side provider. Use no credentials during offline benchmarks.|
|MCP_ENDPOINT, VECTOR_ENABLED|Optional private MCP and retrieval. Leave unset for the local tool process.|
|SUPABASE_PROJECT_REF, SUPABASE_PUBLISHABLE_KEY, ARGO_EMAIL, ARGO_PASSWORD|Existing private archive restore. The scheduled writer uses its existing OIDC path.|
|WATCH_OPERATOR_HASH, WATCH_ENABLE_DELIVERY=1|Hash of the approved browser key and explicit relay activation. Keep delivery disabled until verified.|
|WATCH_EMAIL_HOST, WATCH_EMAIL_USER, WATCH_EMAIL_PASSWORD, WATCH_EMAIL_FROM, WATCH_EMAIL_TO|Fixed TLS SMTP mailbox and destination.|
|WATCH_TELEGRAM_TOKEN, WATCH_CHAT_ID|Optional fixed bot route. No credentials in browser code.|

**Recurring cost estimate.** The offline pilot adds US$0/month in service charges on existing hardware. A hosted trial can cost US$0 incrementally only within available quotas. For a durable pilot reserve an indicative US$15–50/month for a small worker, API, database and backups, plus any model tokens, network egress and mail. This is a planning allowance, not a provider quote. Check current quotas and pricing before activation. No R2 bucket, billing or account change is required for the tested local setup.
