-- 1. Match Jobs (Already created, keeping it for completeness)
create or replace function match_jobs (
  query_embedding vector(1536),
  match_threshold float,
  match_count int,
  filter_company text default null
)
returns table (
  id bigint,
  title text,
  url text,
  company_name text,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    jobs.id,
    jobs.title,
    jobs.url,
    jobs.company_name,
    1 - (jobs.description_embedding <=> query_embedding) as similarity
  from jobs
  where 1 - (jobs.description_embedding <=> query_embedding) > match_threshold
  and (filter_company is null or jobs.company_name = filter_company)
  order by jobs.description_embedding <=> query_embedding
  limit match_count;
end;
$$;

-- 2. Match News
create or replace function match_news (
  query_embedding vector(1536),
  match_threshold float,
  match_count int,
  filter_company text default null
)
returns table (
  id bigint,
  title text,
  url text,
  date date,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    news.id,
    news.title,
    news.url,
    news.date,
    1 - (news.content_embedding <=> query_embedding) as similarity
  from news
  where 1 - (news.content_embedding <=> query_embedding) > match_threshold
  and (filter_company is null or news.company_name = filter_company)
  order by news.content_embedding <=> query_embedding
  limit match_count;
end;
$$;

-- 3. Match Instagram Posts
create or replace function match_instagram_posts (
  query_embedding vector(1536),
  match_threshold float,
  match_count int
)
returns table (
  id bigint,
  caption text,
  url text,
  likes_count int,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    ip.id,
    ip.caption,
    ip.post_url as url,
    ip.likes_count,
    1 - (ip.caption_embedding <=> query_embedding) as similarity
  from instagram_posts ip
  where 1 - (ip.caption_embedding <=> query_embedding) > match_threshold
  order by ip.caption_embedding <=> query_embedding
  limit match_count;
end;
$$;
