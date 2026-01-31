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

def generate_news_embeddings():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Error: GEMINI_API_KEY not found.")
        return 0, 0

    genai.configure(api_key=api_key)
    supabase = get_supabase_client()

    print(f"Fetching up to {FETCH_LIMIT} news items without embeddings...")
    response = supabase.table("news") \
        .select("id, summary, content, title") \
        .is_("content_embedding", "null") \
        .limit(FETCH_LIMIT) \
        .execute()
    
    items = response.data
    if not items:
        print("No news items found needing embeddings.")
        return 0, 0

    print(f"Found {len(items)} items. Generating embeddings in batches...")

    success_count = 0
    
    for i in range(0, len(items), API_BATCH_SIZE):
        batch = items[i : i + API_BATCH_SIZE]
        
        if i > 0:
            print(f"Waiting {RATE_LIMIT_DELAY}s...")
            time.sleep(RATE_LIMIT_DELAY)
            
        try:
            texts = []
            valid_indices = []
            
            for idx, item in enumerate(batch):
                title = item.get('title') or ""
                summary = item.get('summary') or ""
                content = item.get('content') or ""
                text = f"Title: {title}\nSummary: {summary}\nContent: {content}"
                if not text.strip(): continue
                if len(text) > 30000: text = text[:30000]
                texts.append(text)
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
                item_id = batch[job_idx]['id']
                
                supabase.table("news") \
                    .update({"content_embedding": embedding}) \
                    .eq("id", item_id) \
                    .execute()
                success_count += 1
                
            print(f"Processed batch {i//API_BATCH_SIZE + 1} ({len(embeddings)} items)")
            
        except Exception as e:
            print(f"Error processing batch starting at index {i}: {e}")
            if "429" in str(e):
                print("Hit rate limit. Cooling down for 60s...")
                time.sleep(60)

    print(f"Finished. Embedded {success_count}/{len(items)} news items.")
    return success_count, len(items)

if __name__ == "__main__":
    generate_news_embeddings()
