import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)

model = "models/gemini-embedding-001"
texts = ["Hello world", "This is a second sentence", "Batching is faster"]

try:
    print("Testing batch embedding...")
    # Trying the standard method first, passing a list if supported users often confuse this
    # But usually it is model.embed_content with list or genai.embed_content with list
    # Official python SDK uses embed_content with 'content' as a list or a list of dicts.
    
    result = genai.embed_content(
        model=model,
        content=texts,
        task_type="RETRIEVAL_DOCUMENT",
        output_dimensionality=1536
    )
    
    if 'embedding' in result:
        # If it returns a list of embeddings
        embeddings = result['embedding']
        print(f"Success! Got {len(embeddings)} embeddings.")
        print(f"Dimension: {len(embeddings[0])}")
    else:
        print(f"Result keys: {result.keys()}")

except Exception as e:
    print(f"Batch via embed_content failed: {e}")
    
    # Try alternate method if above fails (sometimes it's a separate method in some SDK versions)
    # result = genai.batch_embed_contents(...) 
