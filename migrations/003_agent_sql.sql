-- Read-only SQL for the agents.
-- The function runs as agent_reader, a role that can only read the four data tables.
-- Even a query that passes the checks in Python cannot change data or read other tables.

do $$
begin
  if not exists (select from pg_roles where rolname = 'agent_reader') then
    create role agent_reader nologin;
  end if;
end
$$;

grant usage on schema public to agent_reader;
grant select on jobs, news, instagram_posts, instagram_comments to agent_reader;

do $$
declare
  t text;
begin
  foreach t in array array['jobs', 'news', 'instagram_posts', 'instagram_comments'] loop
    execute format('drop policy if exists agent_read on %I', t);
    execute format('create policy agent_read on %I for select to agent_reader using (true)', t);
  end loop;
end
$$;

create or replace function execute_sql(query_text text)
returns json
language plpgsql
stable
security definer
set search_path = public
as $$
declare
  result json;
begin
  if query_text !~* '^\s*(select|with)\s' or query_text ~ ';' then
    raise exception 'Only a single SELECT statement is allowed';
  end if;
  -- At most 50 rows, so that a result cannot flood the context of the model
  execute 'select json_agg(t) from (select * from (' || query_text || E'\n) q limit 50) t' into result;
  return result;
end;
$$;

-- Hand the function over to agent_reader; the role needs these rights only for the transfer
grant agent_reader to current_user;
grant create on schema public to agent_reader;
alter function execute_sql(text) owner to agent_reader;
revoke create on schema public from agent_reader;

-- Only the server-side key may call it
revoke execute on function execute_sql(text) from public;
do $$
begin
  if exists (select from pg_roles where rolname = 'anon') then
    revoke execute on function execute_sql(text) from anon, authenticated;
  end if;
  if exists (select from pg_roles where rolname = 'service_role') then
    grant execute on function execute_sql(text) to service_role;
  end if;
end
$$;
