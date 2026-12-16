# Optional accounts and scheduled OceanWatch rules

## User guide

Open **OceanWatch → Projects** or visit [Projects](https://floatchat-ocean.onrender.com/#projects). Explore, ask questions, run investigations, save guest projects and export without signing in. Guest records are linked to a random key kept in the browser. They can disappear on a server rebuild or become inaccessible after clearing site storage. Export before leaving.

Choose **Sign in or create an account** when account storage is available. Use an individual email address and confirm it before signing in. Reloading ends the tab's sign-in. Sign back in on any device to reopen the same collection. Use **Personalize your workspace** to set a display name, question language, region and measurement for OceanWatch and Health. Sign out on shared devices and clear the current conversation using **New analysis**.

Account and guest collections are separate. There is no automatic import of guest work. Open a guest analysis, then sign in and save it to a new project if needed. A saved entry contains the note, filters, version, counts, selected view and optional transcript or bookmark. Rerunning filters against a newer archive may change results. Raw NetCDF profiles are never duplicated in an account.

Under **Manage access**, the owner can create a one-use, 24-hour code. Share it privately. A guest invitation works with a guest browser and an account invitation requires a signed-in collaborator. Viewers read and export. Editors can also add entries. Access lasts 30 days or until revoked. Deleting a project removes entries, membership and unused invitations. Exports and copies held by collaborators remain outside FloatChat.

Open **Alerts** while signed in to create an in-app rule. The existing scheduled archive job checks retained, newly received observations measured within 30 days, received after saving or changing the rule. The newest matching profile contributes the 25 m band furthest beyond the threshold. An absolute threshold can match without a usable baseline. Seasonal and score rules require calculated evidence. A cooldown limits notification frequency. Hourly cooldown does not schedule hourly imports. Reopen Alerts to see the latest 50 messages. Pausing stops matching. Deleting an account rule clears its history. Guest rules do not participate in cloud monitoring. No personal email or Telegram delivery is enabled.

## Enable on the existing project

1. Check the target project, confirm email authentication, allow your confirmation redirect origin and review free-tier quotas. Use the configured Supabase project for both the web service and the scheduled job.
2. Apply [the migration](../supabase/migrations/202612160001_research.sql) once with an authorized database administrator. It is transactional and creates a new schema, seven private tables and three functions. Leave the private schema out of the Data API's exposed schemas. Never run the SQL files under tests against a hosted project.
3. Use the existing SUPABASE_PROJECT_REF and SUPABASE_PUBLISHABLE_KEY. No database password or service-role key goes in the app. The GitHub OIDC writer UUID must match the existing floatchat-session function. Changing projects requires updating this UUID, the Auth origin and any static-host CSP. Keep archive reader and writer identities out of interactive sessions.
4. Verify GET /api/v1/account returns ready true. Only a public publishable key may appear there. Test with two consenting confirmed users. Save a project, reopen it in another session, invite the second account, revoke access, create and pause a rule, then delete the test objects. Inspect the next archive job's notification count and warnings. A successful archive alone does not prove notification delivery.

When storage is unavailable the guest tools stay usable. Before migration, only a missing readiness function enables the clearly labeled legacy temporary sign-in option. This verifies the account against Supabase Auth and keeps the original separate temporary collection. Sign out and back in after activation. An outage never downgrades an existing cloud session. Signed-in requests fail explicitly and never write to the guest database. A failed write may have completed on the server. Check the collection before retrying. If rollback is needed, revert the web and worker code and retain the private tables. Existing temporary server records do not migrate on deployment.

## Access and resource limits

PostgREST validates each account JWT. The workspace function checks the confirmed identity, ownership and unexpired roles on every operation. All private tables have RLS enabled and direct client grants revoked. Fixed operations use a locked search path. Only the readiness function is callable anonymously. Users can submit their own content through the API. Treat shared entries as user-authored and rerun filters to verify evidence. Access tokens stay in memory and are sent only to scoped APIs and Supabase logout. Sign in again after token expiration.

The archive writer only receives active rules and version identifiers through the monitoring function. It receives no project notes or account addresses. Python uses the existing OceanWatch matcher on QC-screened data after activation. Rule versions reject concurrent edits. A unique key and transactional checks suppress duplicate profile notifications and enforce cooldowns. Temporary failures get one immediate retry. Later syncs reconsider recent retained profiles, so expired or displaced matches can be missed. A monitoring failure emits a workflow warning and leaves the science release intact.

Per owner limits are 20 projects and 20 rules. Each project supports 100 entries and up to 50 memberships plus outstanding codes. Each rule retains at most 50 notifications. These are per-account limits, not a global storage budget. Monitor database, Auth, bandwidth and archive usage before increasing traffic. This change provisions no additional paid services.

## Reproduce checks

Run the following from the repository root using the project Python environment. Use a **new empty disposable PostgreSQL database** for the SQL command. The stub creates temporary test identities and roles in that database.

```sh
python -m pytest -q -m 'not browser and not live and not postgis'
node tests/bridge.test.cjs
node tests/languages.test.mjs
node tests/docs.test.mjs
psql -X -v ON_ERROR_STOP=1 "$DISPOSABLE_TEST_DATABASE_URL" \
  -f tests/workspace-auth-stub.sql \
  -f supabase/migrations/202612160001_research.sql \
  -f tests/workspace.sql
```
