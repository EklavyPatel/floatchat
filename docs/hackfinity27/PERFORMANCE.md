# Measured performance and acceptance tests

Local development machine, SQLite, in-process ASGI. No public traffic or paid model queries. A test runner with restricted sockets executed callbacks inline. Timing includes local work and contention. Hardware, network, cold start, hosting, browser paint and model latency will differ.

## Repeated identical requests

[Before](before.json) and [after](after.json) used `python -m scripts.benchmark` with the same original five files, 295 profiles, revision argo-4ad69e5d0574. Use a separate fresh migrated SQLite database and `python -m pipelines.argo.pipeline demo` for this control. The comparison includes five requests per operation. Before timings came from the original code. Cache reuse dominates the after median. Machine load was uncontrolled.

| Operation | Before median ms | After median ms | After maximum ms |
|---|---:|---:|---:|
|One-period search|167.7|5.1|33.1|
|Two periods|190.5|5.6|44.9|
|Limited planner over MCP|934.4|682.7|710.0|

The cache key includes revision and full filters. Each request receives a new analysis ID and access is rechecked. Limits are 25 cached results or 320,000 matched rows, plus 2,000 active handles. Chart and analysis exports remain separate. The client loads watch.js on demand, displays up to 50 matched profiles per page, and uses existing globe, dive and region renderers.

## Concurrent pilot

After preparing the pilot at **data/floatchat.db**, run `python -m scripts.load27`. The script removes external database and provider overrides. [Raw results](load.json) from four client threads, each with its own event loop and cookie jar, include five rounds of catalog, positions, search and watch, followed by chat, investigation and PDF. One separate client tests a rate burst. Percentiles use nearest rank.

| Route | n | P50 ms | P95 ms | P99 ms |
|---|---:|---:|---:|---:|
|Catalog|20|186.07|836.44|1056.24|
|Positions|20|130.80|398.77|475.44|
|Search|20|509.01|1057.82|1780.27|
|Watch|20|275.16|1089.29|1740.16|
|Local chat|4|1805.31|2305.46|2305.46|
|Investigation|4|2370.20|2947.07|2947.07|
|PDF|4|752.32|1134.46|1134.46|
|Indexed screening count|40|0.38|0.98|75.32|

All four scripted workflows completed, 92/92 responses were successful in 13.256 s, averaging 6.94 requests/s. Median summed API time per workflow was 12.49 s. Four local chat responses took place during the mixed workload. Live LLM throughput is unknown. The separate burst returned 25 successes and one HTTP 429. Peak process RSS was 191.92 MiB excluding child processes. This short test cannot estimate a service capacity ceiling. Tail samples are few. No time savings versus human work have been measured.

## Regression record

- Original 61-test gate passed. A later conversation assertion caught a southern coordinate label regression. The fix passed focused API tests and subsequent complete local gates.
- Final Python run passed 69 tests, 13 deselected by the optional live, browser and PostGIS markers. JavaScript bridge passed three and languages passed four. Commands are in [REPORT](REPORT.md). Fresh SQLite migration, archive rebuild, source verification and recipe replay passed. A netCDF4 import emitted a NumPy binary-size warning. Parsing and the independent oracle passed. Recheck binary wheels in the target runtime.
- Browser routes served the local HTML, scripts, styles and captured real ASGI responses on an isolated test origin. All seven research tabs opened at 1440, 768 and 390 px without horizontal overflow. Escape closed the dialog. Rechecked tablet header spacing. Demo → July evidence → same-depth salinity → temperature → Ocean X-Ray produced 484.564 m and 12.632 °C. No production API was used. Browser session persistence, real socket streaming, image delivery, physical touch and voice were outside this check.
- Remaining bottlenecks include scanning screening JSON, rebuilding complete revisions, PDF rendering, concurrent SQLite writes and repeated MCP process creation. Before wider use, measure a staging replica with multiple archive sizes, database statement timings, GPU frame budgets, bandwidth limits and longer concurrency runs.
