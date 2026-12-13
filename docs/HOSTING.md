# FloatChat public demo

Open [the Vercel website](https://floatchat-ocean-nine.vercel.app/) or check [API readiness](https://floatchat-ocean.onrender.com/health/ready). The first request after inactivity can take a minute. If the startup banner persists, open readiness and then reload the site.

Vercel serves apps/web and forwards API calls through api/bridge.js to the Singapore Render service. The gateway preserves the FloatChat session cookie and streams exports. The free Render instance uses the checked-in Argo files and rebuilds SQLite during deployment. A restart can clear sessions. Download a recipe before sharing an analysis. The assistant runs in limited mode unless OPENAI_API_KEY is configured on Render. A paid model is optional.

## Deployment status

The gateway, playback and scheduled workflow are on GitHub main. Render automatically picks up commits. No additional push is required to configure storage.

The current Vercel production deploy was uploaded directly. In SFIC, connect the existing floatchat-ocean project to EklavyPatel/floatchat after granting the Vercel GitHub app repository access. Set Root Directory to apps/web, framework Other, output directory . and leave the build command empty. Render tracks main. Use the existing [Render service](https://dashboard.render.com/web/srv-dcf8fc2vcj2c73cd6sqg) to avoid creating duplicates. The blueprint supports a fresh installation. If its hostname changes, update the fixed URLs in both bridge.js and vercel.json.

## Connect an existing Supabase project

The bundled demo runs without credentials. To enable daily imports use a dedicated [Supabase project](https://supabase.com/dashboard) with the Data API and email authentication enabled. Cloudflare and administrator keys are unnecessary. No changes are needed on Vercel.

1. Open Storage and create a **private** bucket named `floatchat-argo`. If it already exists, check that it is private. Check for existing broad storage policies that might grant access to other users.
2. Under Authentication → Users, add two dedicated users with distinct email addresses you control and random passwords. Confirm both users. Save their UUIDs, emails and passwords separately. These are service logins for the importer and web build. Keep your personal dashboard login private.
3. In SQL Editor run [catalog.sql](../deploy/catalog.sql) once after replacing **every** `READER_UUID` and `WRITER_UUID` with the appropriate user ID. This version creates public.floatchat_archive with row-level security and private Storage policies. The previous private floatchat.catalog table, if present, is left untouched. The new archive starts empty.
4. Under project settings find the Project Reference ID and API Keys → Publishable key. Configure the following values. Save all four Render settings together and rebuild.

| Name | [Render environment](https://dashboard.render.com/web/srv-dcf8fc2vcj2c73cd6sqg) | [GitHub Actions secrets](https://github.com/EklavyPatel/floatchat/settings/secrets/actions) |
|---|---|---|
| `SUPABASE_PROJECT_REF` | 20-character project reference | Same |
| `SUPABASE_PUBLISHABLE_KEY` | Key starting with sb_publishable_ | Same |
| `ARGO_EMAIL` | Reader email | Writer email |
| `ARGO_PASSWORD` | Reader password | Writer password |
| `RENDER_DEPLOY_HOOK` | Copy from Settings → Deploy → Deploy Hook | Paste the private hook URL |

5. Verify [Render readiness](https://floatchat-ocean.onrender.com/health/ready). A null manifest loads the bundled archive. Set the [repository Actions variable](https://github.com/EklavyPatel/floatchat/settings/variables/actions) `ARGO_ENABLED` to `true`. Open [Refresh Argo archive](https://github.com/EklavyPatel/floatchat/actions/workflows/argo.yml) and run it manually on main. Check workflow logs, Storage objects, the Render build and the website’s Data sources. A manual run retries the deployment hook even if the manifest has not changed.

Scheduled runs start at 03:37 UTC (09:07 IST). The runner retains previous observations and selects the latest indexed core profile per region per year since 2021. Coverage is sparse. It checks source files and verifies uploads before advancing the PostgreSQL catalog. Render rebuilds its local SQLite query database from the catalog, original archive and new NetCDF files. No session database leaves the service.

Monitor storage and egress. The 400-file, 250 MB active source and 4,000-profile checks do not limit older objects. Back up the catalog and referenced objects. Disable ARGO_ENABLED to pause imports. To return to bundled data, remove SUPABASE_PROJECT_REF on Render and rebuild. Configured builds fail on corrupt remote data.

Run `make test` and `node tests/bridge.test.cjs` before releases. The Supabase tests simulate HTTP responses. A live workflow and verified deployment are required before claiming current GDAC coverage.
