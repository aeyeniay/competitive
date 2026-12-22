-- Semantic search: cosine similarity combined with a filter for the company

create or replace function match_jobs (
  query_embedding vector(1536),
  match_threshold float,
  match_count int,
  filter_company text
)
returns table (title text, location text, url text, similarity float)
language sql stable
as $$
  select t.title, t.location, t.url, 1 - (t.description_embedding <=> query_embedding)
  from jobs t
  where 1 - (t.description_embedding <=> query_embedding) > match_threshold
    and t.company_name = filter_company
  order by t.description_embedding <=> query_embedding
  limit match_count;
$$;

create or replace function match_news (
  query_embedding vector(1536),
  match_threshold float,
  match_count int,
  filter_company text
)
returns table (title text, date date, url text, similarity float)
language sql stable
as $$
  select t.title, t.date, t.url, 1 - (t.content_embedding <=> query_embedding)
  from news t
  where 1 - (t.content_embedding <=> query_embedding) > match_threshold
    and t.company_name = filter_company
  order by t.content_embedding <=> query_embedding
  limit match_count;
$$;

create or replace function match_instagram_comments (
  query_embedding vector(1536),
  match_threshold float,
  match_count int,
  filter_company text
)
returns table (username text, comment_text text, likes_count int, post_url text, similarity float)
language sql stable
as $$
  select t.username, t.comment_text, t.likes_count, p.post_url, 1 - (t.comment_embedding <=> query_embedding)
  from instagram_comments t
  join instagram_posts p on p.id = t.post_id
  where 1 - (t.comment_embedding <=> query_embedding) > match_threshold
    and p.username ilike '%' || filter_company || '%'
  order by t.comment_embedding <=> query_embedding
  limit match_count;
$$;
