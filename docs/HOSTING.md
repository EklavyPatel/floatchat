# FloatChat public demo

Open [the Vercel website](https://floatchat-ocean-nine.vercel.app/) or check [API readiness](https://floatchat-ocean.onrender.com/health/ready). The first request after inactivity can take a minute. If the startup banner persists, open readiness and then reload the site.

Vercel serves apps/web and forwards API calls through api/bridge.js to the Singapore Render service. The gateway preserves the FloatChat session cookie and streams exports. The free Render instance uses the checked-in Argo files and rebuilds SQLite during deployment. A restart can clear sessions. Download a recipe before sharing an analysis. The assistant runs in limited mode unless OPENAI_API_KEY is configured on Render. A paid model is optional.

## Publish repository changes

Run from the repository root on main with GitHub write access including workflows.

```sh
git add .github/workflows/argo.yml apps/web/api/bridge.js apps/web/vercel.json \
  apps/web/assets/{app.js,charts.js,workspace.css} deploy/{build-web.sh,catalog.sql,storage.txt} \
  pipelines/argo/cloud.py render.yaml requirements.cloud.txt tests/{bridge.test.cjs,test_cloud.py} \
  README.md PROGRESS.md docs/HOSTING.md
git diff --cached --stat
git commit -m "Deploy FloatChat gateway and add verified Argo refresh and date playback"
git push origin main
```

The current Vercel production deploy was uploaded directly. In SFIC, connect the existing floatchat-ocean project to EklavyPatel/floatchat after granting the Vercel GitHub app repository access. Set Root Directory to apps/web, framework Other, output directory . and leave the build command empty. Render tracks main. Use the existing [Render service](https://dashboard.render.com/web/srv-dcf8fc2vcj2c73cd6sqg) to avoid creating duplicates. The blueprint supports a fresh installation. If its hostname changes, update the fixed URLs in both bridge.js and vercel.json.

## Optional daily Argo imports

Leave ARGO_ENABLED unset for the bundled demo. Review each provider's limits before activating cloud storage. Use a dedicated private bucket and a Supabase project. Keep credentials out of git and browser files.

1. Run deploy/catalog.sql once in Supabase. Set strong, distinct passwords for floatchat_reader and floatchat_writer via the database administrator's password controls. Use TLS Postgres connection strings for the two logins, using the session pooler for IPv4 if necessary. Keep the floatchat schema private.
2. Create a private R2 bucket. Create separate bucket-scoped read and read/write credentials. In Render set CATALOG_URL for the reader plus R2_ACCOUNT_ID, R2_BUCKET, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY for read access. Do this after pushing the cloud build. Leave DATABASE_URL and READ_DATABASE_URL unset. With an empty catalog the service boots from the original archive.
3. In [GitHub Actions secrets](https://github.com/EklavyPatel/floatchat/settings/secrets/actions) set the same five names using the writer and read/write credentials, and RENDER_DEPLOY_HOOK using the existing service's private deploy hook. Set the repository Actions variable ARGO_ENABLED to true. Run Refresh Argo archive manually on main and inspect the workflow, Render build and Data sources in the UI. Scheduled runs start at 03:37 UTC. A manual run also retries the hook after a failed deployment.
4. The runner selects the newest indexed core profile per region per year since 2021, retaining previous observations. Coverage is sparse. It checks QC, profile retention, sample values and source checksums before publication. R2 stores new NetCDF objects by SHA-256. Supabase holds the active manifest. Render rebuilds a local query database from that manifest and the bundled files. No session database leaves the service.
5. Monitor provider usage including old object versions. The 400-file, 250 MB active source and 4,000-profile checks do not limit total historic R2 usage. Back up the catalog before manual changes and keep referenced objects. Disable ARGO_ENABLED to pause. To revert to the bundled snapshot, remove CATALOG_URL on Render and redeploy. A corrupt remote source stops a configured build.

Run `make test` and `node tests/bridge.test.cjs` before releases. The cloud tests use simulated object storage and catalog writes. Live provider access and a successful workflow run are required to claim current GDAC coverage.
