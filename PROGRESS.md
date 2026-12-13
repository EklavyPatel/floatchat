# FloatChat milestone checklist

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
- [ ] **Live services.** OpenAI requires an API key and provider access. Chroma and the private HTTP MCP stack require the integration image and model cache. Docker daemon access was denied in this environment, leaving live PostGIS and proxy checks open.
- [ ] **Remote dataset refresh.** The documented GDAC mirrors were unreachable from this shell. Verify the 2023 snapshot and any genuine adjusted BGC before demonstrating those observations.

The frontend uses local JavaScript, WebGL globe imagery and SVG charts and overlays. The offline persistence mode uses SQLite, classic NetCDF uses SciPy, and the offline depth formula is checked against TEOS-10 reference output. The [verification record](docs/VERIFICATION.md) describes verified and pending modes.
