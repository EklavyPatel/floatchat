#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=reader_pass="$POSTGRES_READER_PASSWORD" --set=ingest_pass="$POSTGRES_INGEST_PASSWORD" --set=session_pass="$POSTGRES_SESSION_PASSWORD" --set=owner="$POSTGRES_USER" <<'SQL'
CREATE ROLE floats_reader LOGIN PASSWORD :'reader_pass';
CREATE ROLE floats_ingest LOGIN PASSWORD :'ingest_pass';
CREATE ROLE floats_session LOGIN PASSWORD :'session_pass';
ALTER ROLE floats_reader SET statement_timeout = '8s';
ALTER ROLE floats_reader SET default_transaction_read_only = on;
GRANT USAGE ON SCHEMA public TO floats_reader, floats_ingest, floats_session;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO floats_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO floats_ingest;
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public GRANT SELECT ON TABLES TO floats_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO floats_ingest;
SQL
