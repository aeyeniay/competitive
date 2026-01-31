-- Clean up old OpenAI embeddings to prepare for Gemini generation
-- Since dimensions match (1536), we don't need to alter columns.
-- But we MUST clear data because vector spaces are incompatible.

update jobs set description_embedding = null;
update news set content_embedding = null;
update instagram_posts set caption_embedding = null;
update instagram_comments set comment_embedding = null;
