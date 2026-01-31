-- Function to allow Agents to execute read-only SQL
-- This enables the "Text-to-SQL" capability for the Agent Swarm.

create or replace function execute_sql(query_text text)
returns json
language plpgsql
security definer
as $$
declare
  result json;
begin
  -- 1. Hard Security Check: Must start with SELECT
  -- This is a secondary line of defense via Postgres itself.
  if lower(trim(query_text)) !~ '^select' then
    raise exception 'Security Violation: Only SELECT statements are allowed via Agent Interface.';
  end if;

  -- 2. Execute dynamic SQL and return result as JSON
  execute 'select json_agg(t) from (' || query_text || ') t' into result;
  return result;
end;
$$;
