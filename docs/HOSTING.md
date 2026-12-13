# FloatChat public demo

Open [the Vercel website](https://floatchat-ocean-nine.vercel.app/) or check [API readiness](https://floatchat-ocean.onrender.com/health/ready). The first request after inactivity can take a minute. If the startup banner persists, open readiness and then reload the site.

Vercel serves apps/web and forwards API calls through api/bridge.js to the Singapore Render service. The gateway preserves the FloatChat session cookie and streams exports. The free Render instance uses the checked-in Argo files and rebuilds SQLite during deployment. A restart can clear sessions. Download a recipe before sharing an analysis. The assistant runs in limited mode unless OPENAI_API_KEY is configured on Render. A paid model is optional.

## Deployment status

The gateway, playback and scheduled workflow are on GitHub main. Render automatically picks up commits. No additional push is required to configure storage.

The current Vercel production deploy was uploaded directly. In SFIC, connect the existing floatchat-ocean project to EklavyPatel/floatchat after granting the Vercel GitHub app repository access. Set Root Directory to apps/web, framework Other, output directory . and leave the build command empty. Render tracks main. Use the existing [Render service](https://dashboard.render.com/web/srv-dcf8fc2vcj2c73cd6sqg) to avoid creating duplicates. The blueprint supports a fresh installation. If its hostname changes, update the fixed URLs in both bridge.js and vercel.json.

## Optional daily Argo imports

Leave ARGO_ENABLED unset for the bundled demo. Review each provider's limits before activating cloud storage. Use a dedicated private bucket and a Supabase project. Keep credentials out of git and browser files.

1. In [Supabase](https://supabase.com/dashboard), create a free project and open SQL Editor. Run [catalog.sql](../deploy/catalog.sql) once. Keep the floatchat schema private. Under Connect choose Session pooler (port 5432). On Ubuntu, install the client with `sudo apt install postgresql-client` if needed. To assign passwords privately, connect with the PostgreSQL client using the pooler host and project reference from that dialog. Enter the project database password when prompted. Run the two password commands inside psql and save distinct randomly generated passwords in a password manager.

   ```sh
   psql "host=POOLER_HOST port=5432 user=postgres.PROJECT_REF dbname=postgres sslmode=require" -W
   ```

   ```text
   \password floatchat_reader
   \password floatchat_writer
   \q
   ```

   Substitute the actual host and reference below. Percent-encode special characters in each password. Use these URLs only in the matching secret fields.

   | Destination | CATALOG_URL template |
   |---|---|
   | Render | `postgresql://floatchat_reader.PROJECT_REF:READER_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require` |
   | GitHub Actions | `postgresql://floatchat_writer.PROJECT_REF:WRITER_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require` |


2. In [Cloudflare](https://dash.cloudflare.com/) open R2 Object Storage and create a private Standard bucket named floatchat-argo. Review subscription terms and [usage charges](https://developers.cloudflare.com/r2/pricing/) before activating. Under R2 API Tokens, create two credentials scoped to that bucket. Choose Object Read only for Render and Object Read & Write for GitHub. Save each Access Key ID and Secret Access Key privately. Use the Cloudflare account ID for R2_ACCOUNT_ID and floatchat-argo for R2_BUCKET. In Render set CATALOG_URL for the reader plus R2_ACCOUNT_ID, R2_BUCKET, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY for read access. Do this after pushing the cloud build. Leave DATABASE_URL and READ_DATABASE_URL unset. With an empty catalog the service boots from the original archive.
3. In [GitHub Actions secrets](https://github.com/EklavyPatel/floatchat/settings/secrets/actions) set the same five names using the writer and read/write credentials, and RENDER_DEPLOY_HOOK using the existing service's private deploy hook. Copy the hook from Render Settings → Deploy → Deploy Hook. Set the [repository Actions variable](https://github.com/EklavyPatel/floatchat/settings/variables/actions) ARGO_ENABLED to true. Run Refresh Argo archive manually on main and inspect the workflow, Render build and Data sources in the UI. Scheduled runs start at 03:37 UTC. A manual run also retries the hook after a failed deployment.
4. The runner selects the newest indexed core profile per region per year since 2021, retaining previous observations. Coverage is sparse. It checks QC, profile retention, sample values and source checksums before publication. R2 stores new NetCDF objects by SHA-256. Supabase holds the active manifest. Render rebuilds a local query database from that manifest and the bundled files. No session database leaves the service.
5. Monitor provider usage including old object versions. The 400-file, 250 MB active source and 4,000-profile checks do not limit total historic R2 usage. Back up the catalog before manual changes and keep referenced objects. Disable ARGO_ENABLED to pause. To revert to the bundled snapshot, remove CATALOG_URL on Render and redeploy. A corrupt remote source stops a configured build.

Run `make test` and `node tests/bridge.test.cjs` before releases. The cloud tests use simulated object storage and catalog writes. Live provider access and a successful workflow run are required to claim current GDAC coverage.
