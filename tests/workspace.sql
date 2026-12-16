-- Run against an empty disposable PostgreSQL database ONLY, after the test Auth stub + migration.
begin;
set local role anon;
do $$
begin
  assert public.floatchat_workspace_ready()=1;
  assert not has_function_privilege('anon','public.floatchat_workspace(text,jsonb)','execute');
  assert not has_function_privilege('anon','public.floatchat_monitor(text,jsonb)','execute');
end $$;
set local role authenticated;
do $$
declare
  alice uuid:='00000000-0000-4000-a000-000000000001';
  bob uuid:='00000000-0000-4000-a000-000000000002';
  writer uuid:='ab761319-ada7-48be-96b8-d2d19afaae7f';
  project jsonb;
  ticket jsonb;
  rule jsonb;
  page jsonb;
  msg jsonb;
begin
  perform set_config('test.uid',alice::text,true);
  begin
    perform * from fc_research.projects;
    raise exception 'raw access';
  exception when insufficient_privilege then null;
  end;
  begin
    perform public.floatchat_monitor('page');
    raise exception 'unprivileged monitoring';
  exception when insufficient_privilege then null;
  end;
  perform public.floatchat_workspace('save_preferences','{"data":{"name":"Alice"}}');
  assert public.floatchat_workspace('preferences')->>'name'='Alice';
  project:=public.floatchat_workspace('create','{"title":"Sea"}');
  assert public.floatchat_workspace('detail',project)->>'role'='owner';
  perform public.floatchat_workspace('add',project||'{"data":{"note":"Private note"}}'::jsonb);
  ticket:=public.floatchat_workspace('invite',project||'{"role":"viewer"}'::jsonb);
  rule:=public.floatchat_workspace('save_rule','{"data":{"channel":"in-app","parameter":"TEMP","frequency":"daily","paused":false}}');
  perform set_config('test.uid',bob::text,true);
  assert public.floatchat_workspace('preferences')='{}'::jsonb;
  assert public.floatchat_workspace('projects')='[]'::jsonb;
  assert public.floatchat_workspace('rules')->'rules'='[]'::jsonb;
  assert public.floatchat_workspace('detail',project)->>'error'='missing';
  assert public.floatchat_workspace('delete_rule',rule)->>'error'='missing';
  assert public.floatchat_workspace('join',ticket)=project;
  assert public.floatchat_workspace('join',ticket)->>'error'='missing';
  assert public.floatchat_workspace('detail',project)->>'role'='viewer';
  assert public.floatchat_workspace('add',project||'{"data":{"note":"bad"}}'::jsonb)->>'error'='missing';
  perform set_config('test.uid',alice::text,true);
  ticket:=public.floatchat_workspace('invite',project||'{"role":"editor"}'::jsonb);
  perform set_config('test.uid',bob::text,true);
  perform public.floatchat_workspace('join',ticket);
  assert public.floatchat_workspace('add',project||'{"data":{"note":"ok"}}'::jsonb)->>'saved'='true';
  assert public.floatchat_workspace('delete_project',project)->>'error'='missing';
  perform set_config('test.uid',writer::text,true);
  page:=public.floatchat_monitor('page')->0;
  assert page->>'id'=rule->>'id' and not page?'owner_id';
  msg:=page||jsonb_build_object('event',jsonb_build_object('profile','sample','parameter','TEMP','received',now()+interval '1 minute'));
  assert public.floatchat_monitor('deliver',jsonb_set(msg,'{event,received}',to_jsonb(now()-interval '1 day')))->>'stored'='false';
  assert public.floatchat_monitor('deliver',msg)->>'stored'='true';
  assert public.floatchat_monitor('deliver',msg)->>'stored'='false';
  assert public.floatchat_monitor('deliver',jsonb_set(msg,'{event,profile}','"another"'))->>'stored'='false';
  perform set_config('test.uid',alice::text,true);
  assert jsonb_array_length(public.floatchat_workspace('rules')->'history')=1;
  perform public.floatchat_workspace('save_rule',rule||'{"data":{"channel":"in-app","parameter":"TEMP","frequency":"daily","paused":true}}'::jsonb);
  perform public.floatchat_workspace('revoke',project);
  perform set_config('test.uid',bob::text,true);
  assert public.floatchat_workspace('detail',project)->>'error'='missing';
  perform set_config('test.uid',writer::text,true);
  assert public.floatchat_monitor('page')='[]'::jsonb;
  assert public.floatchat_monitor('deliver',msg)->>'stored'='false';
  perform set_config('test.uid',alice::text,true);
  assert jsonb_array_length(public.floatchat_workspace('detail',project)->'entries')=2;
  assert public.floatchat_workspace('delete_project',project)->>'removed'='true';
  assert public.floatchat_workspace('delete_rule',rule)->>'removed'='true';
  perform set_config('test.uid','00000000-0000-4000-a000-000000000003',true);
  begin
    perform public.floatchat_workspace('projects');
    raise exception 'unconfirmed access';
  exception when insufficient_privilege then null;
  end;
end $$;
rollback;
