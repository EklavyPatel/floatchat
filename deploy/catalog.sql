-- Run once as the Supabase project administrator. Set separate login passwords privately.
CREATE SCHEMA floatchat;
REVOKE ALL ON SCHEMA floatchat FROM PUBLIC;
CREATE TABLE floatchat.catalog (
    id smallint PRIMARY KEY CHECK (id = 1),
    manifest jsonb NOT NULL
);
CREATE ROLE floatchat_reader LOGIN;
CREATE ROLE floatchat_writer LOGIN;
GRANT USAGE ON SCHEMA floatchat TO floatchat_reader, floatchat_writer;
GRANT SELECT ON floatchat.catalog TO floatchat_reader, floatchat_writer;
GRANT INSERT, UPDATE ON floatchat.catalog TO floatchat_writer;
