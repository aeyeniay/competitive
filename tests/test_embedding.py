import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("EMB_KEY")
base_url = os.getenv("BASE_URL")

if not api_key:
    print("Error: EMB_KEY not found in .env")
    exit(1)

if not base_url:
    print("Error: BASE_URL not found in .env")
    exit(1)

print(f"Connecting to {base_url} with model text-embedding-3-large...")

client = OpenAI(
    base_url=base_url,
    api_key=api_key,
)

try:
    response = client.embeddings.create(
        input="This is a test sentence for embedding generation.",
        model="text-embedding-3-large",
        dimensions=1536
    )
    
    embedding = response.data[0].embedding
    print(f"Success! Generated embedding with dimension: {len(embedding)}")
    print(f"First 5 values: {embedding[:5]}")

except Exception as e:
    print(f"Error generating embedding: {e}")
