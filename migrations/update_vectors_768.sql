-- Migration to update vector dimensions from 1536 (OpenAI) to 768 (Gemini text-embedding-004)
-- WARNING: This will clear existing embeddings as dimensions must match.

-- 1. Jobs Table
alter table jobs alter column description_embedding type vector(768);
update jobs set description_embedding = null; -- Clear old data (optional if type change doesn't enforce null, but safer)

-- 2. News Table
alter table news alter column content_embedding type vector(768);
update news set content_embedding = null;

-- 3. Instagram Posts Table
alter table instagram_posts alter column caption_embedding type vector(768);
update instagram_posts set caption_embedding = null;

-- 4. Instagram Comments Table
alter table instagram_comments alter column comment_embedding type vector(768);
update instagram_comments set comment_embedding = null;
