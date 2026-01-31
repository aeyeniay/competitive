import sys
import os
# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import google.generativeai as genai
from dotenv import load_dotenv
from execution.db_manager import get_supabase_client

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)
supabase = get_supabase_client()

model = "models/gemini-embedding-001"
dims = 1536
query_text = "Marketing"

print(f"Testing Semantic Search for '{query_text}' with {dims} dimensions...")

try:
    # 1. Embed Query
    res = genai.embed_content(
        model=model,
        content=query_text,
        task_type="RETRIEVAL_QUERY",
        output_dimensionality=dims
    )
    vec = res['embedding']
    print(f"Query Vector Generated (Len: {len(vec)})")
    
    # 2. Search
    params = {
        "query_embedding": vec,
        "match_threshold": 0.1, # Low threshold for test
        "match_count": 3,
        "filter_company": None
    }
    
    rpc_res = supabase.rpc("match_jobs", params).execute()
    
    if rpc_res.data:
        print(f"Success! Found {len(rpc_res.data)} matches:")
        for job in rpc_res.data:
            print(f"- {job['title']} (Sim: {job.get('similarity'):.4f})")
    else:
        print("No matches found (Database might still be populating or threshold too high).")
        
except Exception as e:
    print(f"Search failed: {e}")
