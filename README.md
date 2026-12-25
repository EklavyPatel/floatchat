# FloatChat

[Open FloatChat](https://floatchat-ocean.onrender.com/#start) · [Search Docs](https://floatchat-ocean.onrender.com/#docs) · [Search profiles](https://floatchat-ocean.onrender.com/#search) · [OceanWatch](https://floatchat-ocean.onrender.com/#watch) · [Surface comparison](https://floatchat-ocean.onrender.com/#surface)

**Hackfinity27** · [Release checks and limitations](docs/hackfinity27/RELEASE.md) · [Implementation](docs/hackfinity27/REPORT.md) · [Historical demonstration](docs/hackfinity27/DEMO.md) · [Scientific methods](docs/hackfinity27/VALIDATION.md) · [Daily imports](docs/HOSTING.md)

Explore Indian Ocean Argo profiles and July 2023 samples near Bermuda and Hawaii on a satellite globe, compare sampled depths in 3D and trace every result to its NetCDF source. FloatChat was inspired by SIH25040 from MoES and INCOIS. It is an independent project.

Choose **Ocean X-Ray** below the map to dive through a full profile. **Scientist** explains the active analysis, checks historical coverage and exports a PDF. See the [90-second demo and scientific methods](docs/EXPEDITION.md).

[Open the cinematic comparison](https://floatchat-ocean.onrender.com/#story) or [skip to the workspace](https://floatchat-ocean.onrender.com/#workspace). In the workspace choose **Bermuda vs Hawaii** to compare two bounded sampling windows for July 2023. Use **Data sources → Where does my data go?** to inspect the storage and AI workflow.

For a standalone demo after local data setup, run `.venv/bin/python -m scripts.build_story`. Open `docs/hackathon/ocean-story.html` directly. The story uses six fixed profiles of WMO 2902269 and works without the API. Chat and new searches require the workspace.

## Save your research

[Open Projects](https://floatchat-ocean.onrender.com/#projects) to work as a guest or sign in when account storage is enabled. Guest projects are temporary. Signed-in workspaces keep personal defaults, shared investigations and OceanWatch rules across devices. See [account setup, privacy and limits](docs/ACCOUNTS.md).

## Find help in FloatChat

Choose **Docs** on the homepage, in the workspace or in OceanWatch. The **?** beside a result title or in Ocean X-Ray opens help for that view. Search for a feature, a scientific term or a problem such as “no reading”. Select an article or press Enter for the first match. Close Docs to return to your place. Use **Search** beside Filters for actual ocean measurements.

Share a guide by adding its topic ID to the URL, for example [reading a profile](https://floatchat-ocean.onrender.com/#docs/profile), [oxygen and pH](https://floatchat-ocean.onrender.com/#docs/bgc) or [saving reports](https://floatchat-ocean.onrender.com/#docs/export). The API reference remains at `/docs`. The interface and guides are in English. The question box and spoken summaries support additional languages.

## Launch locally

Requires Python 3.14 with `venv` and `make`. Chrome or Chromium is used for browser tests. Ubuntu systems that need these packages can install them with `sudo apt install python3-venv make`.

```sh
make setup
make migrate
.venv/bin/python -m pipelines.argo.pilot
make verify-data
make demo
```

Open **http://127.0.0.1:8050**. `make demo` migrates SQLite, imports the bundled original NetCDF files and starts FastAPI. A repeat launch keeps an active verified Argo snapshot. An explicit `make demo-data` selects the bundled archive. API documentation is at **http://127.0.0.1:8050/docs**. After package installation, the bundled archive, coastline, local planner and read-only MCP service run offline.

The pilot step includes pinned BGC profiles for offline use. Open **Search** or press **Ctrl+K** and try `pH South Pacific`. If the active float has no usable readings for a parameter, search across the archive and open a match. Running only `make demo` on an empty database starts with the smaller core archive.

floatchat-ocean.onrender.com/#start
<img width="422" height="46" alt="image" src="https://github.com/user-attachments/assets/6c61065e-36cc-406a-b706-e1d27dfc6f2b" />


### Use the globe and depth slices

- Drag **3D Globe** to rotate. Pinch, use **+ / −** or hold **Ctrl** while scrolling to zoom. Use **Show whole Earth** for the global view and **Reset map extent** for the Indian Ocean. The **2D Map** is available as a coastline reference or as a fallback if WebGL is unavailable.
- Draw or enter an area in **Coordinates**, then apply it. The **3D Region** presents the selected area with a horizontal slice. Drag to orbit, choose **Top view** to look down, or move the **Depth slice** slider. Select a reading to see its value, depth and float ID.
- Ask “What is the salinity in this region?” after selecting an area. The assistant runs the scoped analysis and displays the corresponding cutaway.
- NASA Blue Marble is bundled historical satellite imagery. The cutaway plots accepted observations on a vertically exaggerated depth axis. Its box represents the filter range, and empty slices show where no readings were accepted.

### Hosted observations

[Daily GDAC imports](https://github.com/EklavyPatel/floatchat/actions/workflows/argo.yml) retain earlier samples and check nine geographic windows for core and biogeochemical profiles. Coverage is sparse. Check the [active snapshot](https://floatchat-ocean.onrender.com/api/v1/catalog) and use the Health tab in OceanWatch to inspect update dates. The default comparison uses earlier dates with overlapping samples.

Run `make live` instead of `make demo` for a local site with a background GDAC updater. Keep the terminal open. It checks on launch when due, then every 24 hours after success. A failed remote check retains the previous archive and retries in an hour. Install `netCDF4` for files outside the classic format. Use `make sync SINCE=2015` for a one-time historical extension. See [deployment notes](docs/DEPLOYMENT.md#scheduled-archive) for storage and coverage limits.

**Browse history** shows monthly counts for all archived positions passing location and time checks. Choose a month and optionally a comparison month. **Latest** opens the newest archived month. Both reset the geographic and float filters while keeping variable, depth and QC. The site checks for a new revision every minute while visible. **Load updated archive** reloads the workspace and resets the current analysis.

### PostgreSQL/PostGIS via Docker

On Ubuntu, install Docker Engine and the Compose v2 plugin if needed.

```sh
sudo apt update
sudo apt install -y docker.io docker-compose-v2
sudo systemctl enable --now docker
sudo docker compose up --build -d
sudo docker compose ps
```

Open **http://localhost:8080**. Compose initializes PostGIS, runs Alembic and imports the bundled snapshot before starting the proxy. If the Docker daemon is available to your current user, `make up` runs the same Compose workflow. See [deployment](docs/DEPLOYMENT.md) for TLS, secrets and optional integrations.

### Ask these questions

1. **Compare temperature in the Arabian Sea in February 2019 and July 2019 to 500 m.** The archived selection has three profiles in each month, all from WMO 2902269. The first-load result contains 239 accepted readings.
2. **Now show salinity for the same area.** The same dates, polygon and depth interval produce 236 accepted readings.
3. **Show temperature depth over time.** Blank cells indicate unsampled dates or bins. Open a depth bin to see the contributing WMO IDs and NetCDF references.

The bundled offline revision is **`argo-4ad69e5d0574`** with **295 profiles from five floats**, spanning **2005-08-28 to 2020-08-05 UTC**. The snapshot has temperature, practical salinity and pressure. The bundled Arabian Sea comparison is sparse because it samples one float. January and July 2023 are outside the bundled coverage. Refresh to acquire those periods when a GDAC mirror is reachable. Adjusted oxygen and chlorophyll are supported by the import/query model. The bundled original files do not contain either variable, and adjusted BGC behavior was tested with a separate synthetic fixture.

### Model and retrieval

Without an API key, the assistant displays **Limited mode**. It parses supported starter questions, date and depth filters, named regions, float IDs and simple follow-ups. It executes the same read-only MCP analysis tools used with the provider. The [public demo](https://floatchat-ocean.onrender.com/) uses Gemini for structured planning, chart interpretation and research notes. Choose **Run research demo** to compare two periods, open Ocean X-Ray and prepare a PDF. In **Ocean scientist**, choose a depth band under **Historical check** and inspect the profile behind it. See the [English, Hindi, Gujarati and Tamil examples](docs/EXPEDITION.md#language-and-voice). The server calculates the numbers and checks the observation selected by Gemini. OpenAI remains an optional planner. See [integration setup](docs/DEPLOYMENT.md).

### Data and tests

| Command | Result |
| --- | --- |
| `make migrate` | Apply versioned migrations locally |
| `make demo-data` | Import the exact bundled archive |
| `make verify-data` | Check each source hash and spot-check six values across two profiles |
| `make refresh YEAR=2023` | Discover, fetch, verify and publish a bounded GDAC snapshot |
| `make index` | Build revision-specific Chroma retrieval using optional dependencies |
| `make test` | Run local scientific, ingestion, API, export and MCP tests |
| `node tests/docs.test.mjs` | Check guide coverage, links, example values and search relevance |
| `make e2e` | Start the local app and run Playwright, or use `FLOATCHAT_TEST_URL` to test a running instance |
| `make down` | Stop Compose and preserve database volumes |

Use `.venv/bin/python -m pipelines.argo.pipeline ingest --local /path/to/argo-files` for verified local NetCDF. To create a separate fixture set, migrate a separate database and use `.venv/bin/python -m pipelines.argo.pipeline fixture`. The fixture is identified across the UI, chat and exports.

### Architecture and verification

The FastAPI API and MCP service share the validated scientific engine in `packages/ocean`. SQLAlchemy and Alembic support SQLite for the offline demo and PostgreSQL/PostGIS in Compose. The browser uses local JavaScript with a WebGL globe and SVG charts and geographic overlays. This is a substitution for the specification’s Dash, Dash Leaflet and Plotly frontend. SciPy handles classic NetCDF in the offline build. The optional integrations image includes netCDF4, xarray and GSW, with current offline depth calculations matching the published TEOS-10 reference.

- [Scientific methods and storage](docs/METHODS.md)
- [API examples and integration configuration](docs/DEPLOYMENT.md)
- [90-second demo](docs/DEMO.md)
- [Requirement mapping and verification log](docs/VERIFICATION.md)
- [Milestone checklist](PROGRESS.md)

Data source and redistribution attribution are in the [bundled archive record](data/argo-sample/README.md). The [NASA WorldWind Blue Marble image](https://github.com/NASAWorldWind/WebWorldWind/blob/develop/images/BMNG_world.topo.bathy.200405.3.2048x1024.jpg) is based on Reto Stöckli’s [Blue Marble Next Generation](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/) work for NASA Earth Observatory. The offline land layer is public-domain [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) 1:110m land geometry, rounded to three decimal places for display.

Team 404 Atlantis  (Hackfinity27)
Aashka Kasera - Team lead & Full Stack Android Developer 
Eklavy Patel - AI agents understanding, AI automations workflow
Gs Ananya - Deep learning , AI ML 
