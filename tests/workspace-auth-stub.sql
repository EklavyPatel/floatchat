-- Empty disposable database only. These test roles stand in for Supabase Auth.
create schema auth;
create role anon;
create role authenticated;
create function auth.uid() returns uuid language sql stable as $$select current_setting('test.uid',true)::uuid$$;
create table auth.users(id uuid primary key, email_confirmed_at timestamptz,is_anonymous boolean default false);
insert into auth.users(id,email_confirmed_at) values
 ('00000000-0000-4000-a000-000000000001',now()),
 ('00000000-0000-4000-a000-000000000002',now()),
 ('00000000-0000-4000-a000-000000000003',null);
