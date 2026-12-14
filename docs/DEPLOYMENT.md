# Deployment and API

## Services and privileges

The default Compose entry point is Caddy at `http://localhost:8080`. It reaches the API over the Docker network. PostgreSQL, optional Chroma and the optional HTTP MCP service have no published host ports. The application runs one Uvicorn worker for the bounded in-process result cache. Authorship and expiry are persisted in the analyses table. The browser sends a random, HTTP-only session identifier. Clear the current session with New analysis.

The migration role owns the schema. The ingest role can update observation tables. The API and MCP use a read-only role with a statement timeout. The analysis session role can create, read and delete expiring result metadata. Configure full connection strings with `DATABASE_URL`, `READ_DATABASE_URL`, `INGEST_DATABASE_URL` and `ANALYSIS_DATABASE_URL` outside Compose.

## Refresh from live GDAC

Argo's GDAC mirrors provide public downloads. From an internet-connected terminal, run:

```sh
make migrate
make refresh YEAR=2023
make verify-data
make demo
```

The refresh selects up to 220 core and adjusted-BGC profile files for January, March and July in the Arabian Sea and near the equator. Change the year to investigate another snapshot. The pipeline stages inputs, validates source records, and activates a successful import. A failure preserves the prior active revision.

You can also bring Argo NetCDF files into a local folder and use its path:

```sh
.venv/bin/python -m pipelines.argo.pipeline ingest --local /path/to/argo-files
.venv/bin/python -m pipelines.argo.pipeline verify --local /path/to/argo-files
```

[Official Argo GDAC data access](https://argo.ucsd.edu/data/data-from-gdacs/) · [Public AWS GDAC mirror](https://registry.opendata.aws/argo-gdac-marinedata/)

## Gemini on Render or locally

Set `GEMINI_API_KEY` only in the Render web service environment. The cloud build installs google-genai. The default `GEMINI_MODEL` is `gemini-3.1-flash-lite`. Keep all credentials out of Vercel, browser code and `.env.example`.

For Docker Compose, put the key and `FLOATCHAT_BUILD_TARGET=integrations` in the ignored `.env` file and run `make up`. For a local shell after `make setup`, run the following in Bash. Enter the key at the hidden prompt. Plain `make demo` reads the process environment.

```bash
.venv/bin/python -m pip install 'google-genai>=1.62,<3'
read -rsp 'Gemini key ' GEMINI_API_KEY
export GEMINI_API_KEY
make demo
unset GEMINI_API_KEY
```

Gemini takes priority if both providers are configured. Questions, selected context and requested chart images can reach the provider. Avoid sensitive inputs. A configured label indicates key presence. Check the actual note in Ocean scientist to confirm a working request. The process permits up to 12 Gemini requests per minute. When the provider is unavailable, supported queries can use local parsing and the PDF can still contain the data analysis.

## Optional OpenAI, Chroma and HTTP MCP

Copy `.env.example` to `.env` for Compose environment settings. Keep live secrets out of the repository and shell history. Set `FLOATCHAT_BUILD_TARGET=integrations`, `OPENAI_API_KEY` and optionally `OPENAI_MODEL`. The pinned extensions provide the OpenAI SDK, Python MCP SDK, Chroma client, sentence-transformer model runtime, GSW, xarray and netCDF4. The extra packages and image pull require connectivity.

```sh
sudo docker compose --profile integrations up --build -d
sudo docker compose --profile integrations run --rm import python -m pipelines.argo.pipeline index
```

Then set `VECTOR_ENABLED=1` and `MCP_ENDPOINT=http://mcp:8090/mcp` in `.env` and rerun `up -d`. On the first indexing run, the container downloads the pinned all-MiniLM-L6-v2 model into the persistent snapshot cache volume. Optional overrides are `EMBEDDING_MODEL`, `EMBEDDING_REVISION`, `HF_HOME`, `CHROMA_HOST`, `CHROMA_PORT` and `CHROMA_PATH`. Chroma collections are scoped to a snapshot revision. Missing or unavailable collections fall back to attributed local definitions. The provider sees validated catalog/context and definitions. The chart-image action also receives an exact computed chart summary. Its selected focus and evidence IDs are validated before application text is rendered.

For local integration setup, run `.venv/bin/python -m pip install -r requirements.production.txt`, set `OPENAI_API_KEY` as needed, and run `make index` before setting `VECTOR_ENABLED=1`. Alternatively leave `MCP_ENDPOINT` empty to use private stdio. Deploying with a key is optional. Only the offline mode, real stdio MCP protocol and simulated model workflow were verified in the restricted development runner.

## Public host, backup and rollback

Set a site hostname in DNS and point it at your Docker-capable host. Replace all four demo database passwords on first setup. Use URI-safe values or percent-encode credentials when writing full database connection URLs. Set `APP_ORIGIN=https://your-domain.example` and `SECURE_COOKIE=1`, then start with the HTTPS overlay:

```sh
sudo docker compose -f compose.yaml -f deploy/compose.tls.yaml up --build -d
curl --fail https://your-domain.example/health/ready
```

Caddy uses its persistent data volume for automatic TLS. The default development bind is set by `HTTP_BIND`; `SITE_ADDRESS` controls the Caddy development listener. Keep PG, MCP and Chroma internal. Use a disposable PostGIS database for the opt-in integration test, `FLOATCHAT_TEST_POSTGIS_URL=postgresql+psycopg://… .venv/bin/python -m pytest -m postgis`.

Back up PostgreSQL and the external user configuration before refreshing or migrating. For example:

```sh
sudo docker compose exec -T db pg_dump -Fc -U floats_admin floatchat > floatchat.dump
sudo docker compose run --rm import python -m pipelines.argo.pipeline refresh --year 2023
```

Use a host cron or systemd timer only when scheduled refresh is wanted. The pipeline keeps failed staging data quarantined where possible. A successful refresh preserves older snapshots for versioned recipes. To roll back the active snapshot, use a transaction as the database owner to clear the active marker and set it for the chosen revision. Rebuild its Chroma collection if needed. Restore a backup into a separate database for validation before replacing a deployment database.

## HTTP examples

In other shells, set `BASE=http://localhost:8080` for Compose or `BASE=http://127.0.0.1:8050` for the local demo. Reuse the same cookie jar to open an analysis.

```sh
curl -fsS -c /tmp/floatchat-cookies "$BASE/api/v1/catalog"
curl -fsS -b /tmp/floatchat-cookies -H 'Content-Type: application/json' \
  -d '{"variable":"TEMP","periods":[{"start":"2019-02-01","end_exclusive":"2019-03-01"}],"depth_max":500}' \
  "$BASE/api/v1/search"
```

The result includes an opaque `id`, normalized `filters`, `counts`, map `profiles`, `groups`, `warnings` and the `snapshot` revision. Use that ID in `GET /api/v1/analyses/{id}/rows?offset=0&limit=25`, `/evidence?group=0&bin=3`, `/methods` and `/export?format=netcdf`. `POST /api/v1/chat` accepts `{"message":"Now salinity","analysis_id":"<id>"}`. `GET /api/v1/floats/2902269/track` returns historical position segments and dates. `GET /api/v1/profiles/{id}` returns source metadata and accepted readings. Additional schema details are available at `/docs` and `/openapi.json`.

The app limits the date span to ten years, a polygon to 64 vertices plus its closing point, the candidate query to 4,000 profiles and matching results to 160,000 readings. Exports permit up to 100,000 rows. The app permits 25 costed operations per browser session per minute. Ingestion uses bounded requests, URL allowlists, retries and verified caches. `ARGO_HOSTS` sets the allowed GDAC hostnames and `DATA_DIR` sets the runtime ingest directory.

## Scheduled archive

On an Internet-connected Linux workstation with the existing environment, stop the previous web process and run

```bash
.venv/bin/python -m pip install netCDF4==1.7.4
make live
```

The background job checks the [Argo GDAC](https://argo.ucsd.edu/data/) core profile index when due. It selects the newest indexed core file for each calendar year since 2021 in each configured region (Arabian Sea, Bay of Bengal and equatorial Indian Ocean). Override the first year with `make live SINCE=2015`. Files selected on previous runs are retained. Source paths and index update timestamps allow reuse of unchanged files. The job only rechecks revisions of files selected by the current index sample. There is no guarantee of continuous observations, full geographic coverage or recent adjusted biogeochemistry. The satellite basemap is historical.

Use `make sync` for a single run. The scheduled job waits 24 hours after success, retries remote failures after one hour and pauses for 24 hours on validation or capacity errors. Stop the local job and site together with Ctrl+C. For a persistent Compose deployment using the integrations image, schedule `docker compose run --rm --no-deps import python -m pipelines.argo.sync --since 2021` daily from the project directory after the database and initial import are ready. Avoid overlapping manual imports.

The worker combines the bundled archive or cached GDAC sources of the active revision with the new selection. It requires the original files and matching checksums. Custom local imports outside this cache require separate management. The existing `make refresh YEAR=...` and `make demo-data` commands explicitly replace the active selection. Use `make sync` to extend it instead. Verify with `make verify-data`. Progress is recorded in `DATA_DIR/sync-status.json`, and the terminal logs diagnostic details.

Each changed revision stores a full database snapshot, so monitor disk usage, especially on PostgreSQL hosts with separate storage. Older revisions remain available for analysis recipes. Each check can download a global compressed index up to 290 MB per mirror and a batch of profiles up to 100 MB per attempt. A local disk guard checks free space before downloading and publishing. The sync stops at 400 source files or 4,000 profiles. Archive expansion beyond these bounds requires more storage and a different retention policy.
