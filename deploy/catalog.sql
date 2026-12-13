-- Run once on a dedicated FloatChat Supabase project with a private floatchat-argo bucket.
-- Replace READER_UUID and WRITER_UUID with two distinct confirmed Auth user IDs.
begin;
do $$
declare
    reader_id uuid := 'READER_UUID';
    writer_id uuid := 'WRITER_UUID';
begin
    if reader_id = writer_id or
       (select count(*) from auth.users where id in (reader_id, writer_id)
        and email_confirmed_at is not null) <> 2 then
        raise exception 'Choose two distinct confirmed Supabase Auth users';
    end if;
    if not exists (select 1 from storage.buckets where id='floatchat-argo' and public=false) then
        raise exception 'Create a private floatchat-argo bucket first';
    end if;
end $$;

create table public.floatchat_archive (
    id smallint primary key check (id = 1),
    manifest jsonb
);
insert into public.floatchat_archive (id) values (1);
alter table public.floatchat_archive enable row level security;
revoke all on public.floatchat_archive from public, anon, authenticated;
grant select, update (manifest) on public.floatchat_archive to authenticated;
create policy floatchat_catalog_read on public.floatchat_archive for select to authenticated
    using ((select auth.uid()) in ('READER_UUID'::uuid, 'WRITER_UUID'::uuid));
create policy floatchat_catalog_publish on public.floatchat_archive for update to authenticated
    using ((select auth.uid()) = 'WRITER_UUID'::uuid)
    with check ((select auth.uid()) = 'WRITER_UUID'::uuid);
create policy floatchat_object_read on storage.objects for select to authenticated
    using (bucket_id = 'floatchat-argo' and name ~ '^argo/[a-f0-9]{64}[.]nc$'
           and (select auth.uid()) in ('READER_UUID'::uuid, 'WRITER_UUID'::uuid));
create policy floatchat_object_add on storage.objects for insert to authenticated
    with check (bucket_id = 'floatchat-argo' and name ~ '^argo/[a-f0-9]{64}[.]nc$'
                and (select auth.uid()) = 'WRITER_UUID'::uuid);
commit;
