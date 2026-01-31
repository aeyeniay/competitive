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
# Batch processing: 50 items per request
# Rate limit: 15 RPM -> 4.5s delay between requests
RATE_LIMIT_DELAY = 4.5 
API_BATCH_SIZE = 50 # Items sent to Gemini in one call
FETCH_LIMIT = 500 # Total items to fetch from DB per run
MODEL_NAME = "models/gemini-embedding-001"
DIMENSIONS = 1536

def generate_embeddings():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Error: GEMINI_API_KEY not found.")
        return 0, 0
        
    genai.configure(api_key=api_key)
    supabase = get_supabase_client()

    print(f"Fetching up to {FETCH_LIMIT} jobs without embeddings...")
    response = supabase.table("jobs") \
        .select("job_id, title, description") \
        .is_("description_embedding", "null") \
        .limit(FETCH_LIMIT) \
        .execute()
    
    jobs = response.data
    if not jobs:
        print("No jobs found needing embeddings.")
        return 0, 0
    
    print(f"Found {len(jobs)} jobs. Generating embeddings in batches of {API_BATCH_SIZE}...")
    
    success_count = 0
    
    # Process in chunks
    for i in range(0, len(jobs), API_BATCH_SIZE):
        batch = jobs[i : i + API_BATCH_SIZE]
        
        # Rate Limit Delay
        if i > 0:
            print(f"Waiting {RATE_LIMIT_DELAY}s...")
            time.sleep(RATE_LIMIT_DELAY)
            
        try:
            # Prepare texts
            texts = []
            valid_indices = [] # Track which items in batch are valid
            
            for idx, job in enumerate(batch):
                text = f"{job.get('title', '')} \n {job.get('description', '')}"
                if len(text) > 30000: text = text[:30000]
                texts.append(text)
                valid_indices.append(idx)
            
            if not texts:
                continue

            # API Call
            result = genai.embed_content(
                model=MODEL_NAME,
                content=texts,
                task_type="RETRIEVAL_DOCUMENT",
                output_dimensionality=DIMENSIONS
            )
            
            embeddings = result.get('embedding', [])
            
            # Map back to DB
            # Ideally use upsert for speed, but loop update is safer if errors occur
            # We'll use loop update for now to keep it simple and robust
            
            for j, embedding in enumerate(embeddings):
                job_idx = valid_indices[j]
                job_id = batch[job_idx]['job_id']
                
                supabase.table("jobs") \
                    .update({"description_embedding": embedding}) \
                    .eq("job_id", job_id) \
                    .execute()
                success_count += 1
                
            print(f"Processed batch {i//API_BATCH_SIZE + 1} ({len(embeddings)} items)")
            
        except Exception as e:
            print(f"Error processing batch starting at index {i}: {e}")
            if "429" in str(e):
                print("Hit rate limit. Cooling down for 60s...")
                time.sleep(60)

    print(f"Finished. Embedded {success_count}/{len(jobs)} jobs.")
    return success_count, len(jobs)

if __name__ == "__main__":
    generate_embeddings()
