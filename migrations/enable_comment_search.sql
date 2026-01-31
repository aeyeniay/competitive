-- Function to match instagram comments using vector similarity
-- Used for finding "complaints", "questions", or specific feedback topics.

create or replace function match_instagram_comments (
  query_embedding vector(1536),
  match_threshold float,
  match_count int,
  filter_company text
)
returns table (
  comment_text text,
  likes_count int,
  username text,
  post_url text,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    ic.comment_text,
    ic.likes_count,
    ic.username,
    ip.post_url,
    1 - (ic.comment_embedding <=> query_embedding) as similarity
  from instagram_comments ic
  join instagram_posts ip on ic.post_id = ip.id
  where 1 - (ic.comment_embedding <=> query_embedding) > match_threshold
  -- Hybrid Filter: Filter posts by company username (or caption content)
  and ip.username ilike '%' || filter_company || '%'
  order by ic.comment_embedding <=> query_embedding
  limit match_count;
end;
$$;
