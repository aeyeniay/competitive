import sys
import os
import time
import google.generativeai as genai
from dotenv import load_dotenv

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from execution.db_manager import get_supabase_client

load_dotenv()

# Configuration
RATE_LIMIT_DELAY = 4.5
API_BATCH_SIZE = 50
FETCH_LIMIT = 500
MODEL_NAME = "models/gemini-embedding-001"
DIMENSIONS = 1536

def generate_instagram_embeddings():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Error: GEMINI_API_KEY not found.")
        return 0, 0

    genai.configure(api_key=api_key)
    supabase = get_supabase_client()

    print(f"Fetching up to {FETCH_LIMIT} instagram posts without embeddings...")
    response = supabase.table("instagram_posts") \
        .select("post_id, caption") \
        .is_("caption_embedding", "null") \
        .limit(FETCH_LIMIT) \
        .execute()
    
    posts = response.data
    if not posts:
        print("No instagram posts found needing embeddings.")
        return 0, 0

    print(f"Found {len(posts)} posts. Generating embeddings in batches...")

    success_count = 0
    
    for i in range(0, len(posts), API_BATCH_SIZE):
        batch = posts[i : i + API_BATCH_SIZE]
        
        if i > 0:
            print(f"Waiting {RATE_LIMIT_DELAY}s...")
            time.sleep(RATE_LIMIT_DELAY)
            
        try:
            texts = []
            valid_indices = []
            
            for idx, post in enumerate(batch):
                caption = post.get('caption') or ""
                if not caption.strip(): continue # Skip empty
                if len(caption) > 30000: caption = caption[:30000]
                texts.append(caption)
                valid_indices.append(idx)
            
            if not texts: continue

            result = genai.embed_content(
                model=MODEL_NAME,
                content=texts,
                task_type="RETRIEVAL_DOCUMENT",
                output_dimensionality=DIMENSIONS
            )
            
            embeddings = result.get('embedding', [])
            
            for j, embedding in enumerate(embeddings):
                job_idx = valid_indices[j]
                post_id = batch[job_idx]['post_id']
                
                supabase.table("instagram_posts") \
                    .update({"caption_embedding": embedding}) \
                    .eq("post_id", post_id) \
                    .execute()
                success_count += 1
                
            print(f"Processed batch {i//API_BATCH_SIZE + 1} ({len(embeddings)} items)")
            
        except Exception as e:
            print(f"Error processing batch starting at index {i}: {e}")
            if "429" in str(e):
                print("Hit rate limit. Cooling down for 60s...")
                time.sleep(60)

    print(f"Finished. Embedded {success_count}/{len(posts)} posts.")
    return success_count, len(posts)

if __name__ == "__main__":
    generate_instagram_embeddings()
