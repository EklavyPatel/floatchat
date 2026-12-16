-- Additive migration. No changes to Auth, Storage policies or the scientific catalog.
begin;
create schema if not exists fc_research;
revoke all on schema fc_research from public, anon, authenticated;

create table fc_research.preferences (
    uid uuid primary key references auth.users on delete cascade,
    data jsonb not null check (octet_length(data::text)<=1024)
);
create table fc_research.projects (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references auth.users on delete cascade,
    title text not null check (length(btrim(title)) between 1 and 96),
    created timestamptz not null default now()
);
create index projects_owner on fc_research.projects(owner_id);
create table fc_research.entries (
    id uuid primary key default gen_random_uuid(),
    project uuid not null references fc_research.projects on delete cascade,
    created timestamptz not null default now(),
    data jsonb not null check (jsonb_typeof(data)='object' and octet_length(data::text)<=48000)
);
create index entries_by_project on fc_research.entries(project,created desc);
create table fc_research.members (
    project uuid references fc_research.projects on delete cascade,
    uid uuid references auth.users on delete cascade,
    permission text not null check (permission in ('viewer','editor')),
    expires timestamptz not null,
    primary key(project,uid)
);
create index membership_by_user on fc_research.members(uid);
create table fc_research.invites (
    digest text primary key,
    project uuid not null references fc_research.projects on delete cascade,
    permission text not null check (permission in ('viewer','editor')),
    expires timestamptz not null default now()+interval '24 hours'
);
create index invites_by_project on fc_research.invites(project);
create table fc_research.rules (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references auth.users on delete cascade,
    changed timestamptz not null default now(),
    version uuid not null default gen_random_uuid(),
    data jsonb not null check (octet_length(data::text)<=8192 and jsonb_typeof(data)='object'
      and data ?& array['frequency','paused'] and data @> '{"channel":"in-app"}' and jsonb_typeof(data->'paused')='boolean'
      and data->>'frequency' in ('hourly','daily','weekly'))
);
create index rules_by_owner on fc_research.rules(owner_id);
create table fc_research.inbox (
    id uuid primary key default gen_random_uuid(),
    rule_id uuid not null references fc_research.rules on delete cascade,
    profile text not null,
    created timestamptz not null default now(),
    data jsonb not null check(octet_length(data::text)<=16384),
    unique(rule_id,profile)
);
create index inbox_by_rule on fc_research.inbox(rule_id,created desc);

-- Deny direct API access. Only these fixed operations can access the private schema.
alter table fc_research.preferences enable row level security;
alter table fc_research.projects enable row level security;
alter table fc_research.entries enable row level security;
alter table fc_research.members enable row level security;
alter table fc_research.invites enable row level security;
alter table fc_research.rules enable row level security;
alter table fc_research.inbox enable row level security;
revoke all on all tables in schema fc_research from public, anon, authenticated;

create function public.floatchat_workspace(op text, payload jsonb default '{}')
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
    who uuid := auth.uid();
    target uuid := (payload->>'id')::uuid;
    value jsonb := payload->'data';
    perm text;
    heading text;
    code text;
    result jsonb;
begin
    if who is null or not exists(select 1 from auth.users u where u.id=who
        and u.email_confirmed_at is not null and not coalesce(u.is_anonymous,false)) then
        raise insufficient_privilege;
    end if;
    if jsonb_typeof(payload) is distinct from 'object' or octet_length(payload::text)>50000 then
        raise invalid_parameter_value;
    end if;
    if op='preferences' then
        return coalesce((select data from fc_research.preferences where uid=who),'{}'::jsonb);
    elsif op='save_preferences' then
        if jsonb_typeof(value) is distinct from 'object' or length(value->>'name')>60
           or (value - array['name','language','region','parameter']) <> '{}'::jsonb
           or exists(select from jsonb_each(value) as kv(k,v) where jsonb_typeof(v)<>'string') then
            raise invalid_parameter_value;
        end if;
        insert into fc_research.preferences values(who,value)
          on conflict (uid) do update set data=excluded.data;
        return value;
    elsif op='projects' then
        select jsonb_agg(jsonb_build_object('id',p.id,'title',p.title) order by p.created desc)
          into result from fc_research.projects p where p.owner_id=who or exists(
            select 1 from fc_research.members m where m.project=p.id and m.uid=who and m.expires>now());
        return coalesce(result,'[]'::jsonb);
    elsif op='create' then
        perform pg_advisory_xact_lock(hashtextextended(who::text,0));
        if (select count(*) from fc_research.projects where owner_id=who)>=20 then
            return '{"error":"limit"}';
        end if;
        insert into fc_research.projects(owner_id,title) values(who,btrim(payload->>'title')) returning id into target;
        return jsonb_build_object('id',target);
    elsif op='join' then
        code:=encode(sha256(convert_to(payload->>'token','UTF8')),'hex');
        -- Lock the project before consuming the invitation, also serializing revocation.
        perform 1 from fc_research.projects where id=(select project from fc_research.invites where digest=code) for update;
        delete from fc_research.invites where digest=code and expires>now() returning project,permission into target,perm;
        if not found then return '{"error":"missing"}'; end if;
        insert into fc_research.members values(target,who,perm,now()+interval '30 days')
          on conflict(project,uid) do update set permission=excluded.permission,expires=excluded.expires;
        return jsonb_build_object('id',target);
    elsif op='rules' then
        return jsonb_build_object('rules',coalesce((
          select jsonb_agg(r.data||jsonb_build_object('id',r.id) order by r.changed desc)
          from fc_research.rules r where r.owner_id=who),'[]'::jsonb),
          'history',coalesce((select jsonb_agg(h.item order by h.created desc) from (
             select i.created,i.data||jsonb_build_object('id',i.id,'delivery','in-app',
                 'created',extract(epoch from i.created)) item
             from fc_research.inbox i join fc_research.rules r on r.id=i.rule_id
             where r.owner_id=who order by i.created desc limit 50) h),'[]'::jsonb));
    elsif op='save_rule' then
        if target is null then
            perform pg_advisory_xact_lock(hashtextextended(who::text,0));
            if (select count(*) from fc_research.rules where owner_id=who)>=20 then
                return '{"error":"limit"}';
            end if;
            insert into fc_research.rules(owner_id,data) values(who,value) returning id into target;
        else
            update fc_research.rules set data=value,changed=now(),version=gen_random_uuid()
              where id=target and owner_id=who;
            if not found then return '{"error":"missing"}'; end if;
        end if;
        return jsonb_build_object('id',target);
    elsif op='delete_rule' then
        delete from fc_research.rules where id=target and owner_id=who;
        if not found then return '{"error":"missing"}'; end if;
        return '{"removed":true}';
    end if;

    select p.title, case when p.owner_id=who then 'owner' else
        (select permission from fc_research.members where project=p.id and uid=who and expires>now()) end
        into heading,perm from fc_research.projects p where p.id=target for update;
    if perm is null then return '{"error":"missing"}'; end if;
    if op='detail' then
        return jsonb_build_object('role',perm,'title',heading,'entries',coalesce((
          select jsonb_agg(e.data||jsonb_build_object('id',e.id,'created',extract(epoch from e.created))
            order by e.created desc) from fc_research.entries e where e.project=target),'[]'::jsonb));
    elsif op='add' and perm in ('owner','editor') then
        if (select count(*) from fc_research.entries where project=target)>=100 then
            return '{"error":"limit"}';
        end if;
        if jsonb_typeof(value) is distinct from 'object'
           or (value - array['note','conversation','view','bookmark','recipe','revision','counts','doi']) <> '{}'::jsonb
           or jsonb_typeof(value->'note') <> 'string' or length(value->>'note')>3000
           or jsonb_typeof(value->'conversation') <> 'string' or length(value->>'conversation')>8000
           or jsonb_typeof(value->'recipe') <> 'object'
           or jsonb_typeof(value->'bookmark') not in ('object','null') then
            raise invalid_parameter_value;
        end if;
        insert into fc_research.entries(project,data) values(target,value);
        return '{"saved":true}';
    elsif op='delete_project' and perm='owner' then
        delete from fc_research.projects where id=target;
        return '{"removed":true}';
    elsif op='invite' and perm='owner' then
        delete from fc_research.invites where project=target and expires<=now();
        delete from fc_research.members where project=target and expires<=now();
        if (select count(*) from fc_research.invites where project=target)+
           (select count(*) from fc_research.members where project=target)>=50 then
            return '{"error":"limit"}';
        end if;
        code:=replace(gen_random_uuid()::text||gen_random_uuid()::text,'-','');
        insert into fc_research.invites(digest,project,permission)
          values(encode(sha256(convert_to(code,'UTF8')),'hex'),target,payload->>'role');
        return jsonb_build_object('token',code);
    elsif op='revoke' and perm='owner' then
        delete from fc_research.invites where project=target;
        delete from fc_research.members where project=target;
        return '{"revoked":true}';
    end if;
    return '{"error":"missing"}';
end $$;

-- Only the existing signed GitHub OIDC archive writer may match or deliver rules.
-- This UUID is the public account identifier in functions/floatchat-session/index.ts.
create function public.floatchat_monitor(op text,payload jsonb default '{}')
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
    result jsonb;
    r fc_research.rules%rowtype;
    evt jsonb:=payload->'event';
    gap interval;
begin
    if auth.uid() is distinct from 'ab761319-ada7-48be-96b8-d2d19afaae7f'::uuid then
        raise insufficient_privilege;
    end if;
    if op='page' then
        select jsonb_agg(to_jsonb(q) order by q.id) into result from (
            select id,version,changed,data from fc_research.rules
            where id>coalesce((payload->>'after')::uuid,'00000000-0000-0000-0000-000000000000'::uuid)
            and data @> '{"paused":false}' order by id limit 100
        ) q;
        return coalesce(result,'[]'::jsonb);
    end if;
    if op is distinct from 'deliver' then raise invalid_parameter_value; end if;
    select * into r from fc_research.rules where id=(payload->>'id')::uuid for update;
    if not found or r.version is distinct from (payload->>'version')::uuid
       or (r.data->>'paused')::boolean or (evt->>'received')::timestamptz<=r.changed
       or evt->>'parameter' is distinct from r.data->>'parameter' then
        return '{"stored":false}';
    end if;
    gap:=case r.data->>'frequency' when 'hourly' then interval '1 hour'
        when 'daily' then interval '1 day' else interval '7 days' end;
    if exists(select 1 from fc_research.inbox where rule_id=r.id and created>now()-gap) then
        return '{"stored":false}';
    end if;
    insert into fc_research.inbox(rule_id,profile,data)
        values(r.id,evt->>'profile',jsonb_build_object('rule',r.data,'event',evt))
        on conflict(rule_id,profile) do nothing;
    if not found then return '{"stored":false}'; end if;
    delete from fc_research.inbox where id in (
       select id from fc_research.inbox where rule_id=r.id order by created desc offset 50);
    return '{"stored":true}';
end $$;
revoke all on function public.floatchat_workspace(text,jsonb), public.floatchat_monitor(text,jsonb) from public, anon;
grant execute on function public.floatchat_workspace(text,jsonb), public.floatchat_monitor(text,jsonb) to authenticated;
-- The login panel can check activation without accessing user data.
create function public.floatchat_workspace_ready() returns integer
language sql immutable security invoker set search_path = '' as $$ select 1 $$;
revoke all on function public.floatchat_workspace_ready() from public;
grant execute on function public.floatchat_workspace_ready() to anon,authenticated;
notify pgrst, 'reload schema';
commit;
