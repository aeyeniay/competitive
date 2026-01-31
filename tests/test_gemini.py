import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("Error: GEMINI_API_KEY not found in .env")
    exit(1)

print(f"API Key found: {api_key[:5]}...{api_key[-5:]}")

# Configure the library
genai.configure(api_key=api_key)

try:
    print("\n--- Listing Available Models (Partial) ---")
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f"Generative Model: {m.name}")
        elif 'embedContent' in m.supported_generation_methods:
            print(f"Embedding Model: {m.name}")
            
    # Test Text Generation
    print("\n--- Testing Text Generation (Gemini 3 Pro) ---")
    model_name = 'models/gemini-3-pro-preview' 
    
    model = genai.GenerativeModel(model_name) 
    response = model.generate_content("Hello, demonstrate your capabilities in one sentence.")
    print(f"Response: {response.text}")
    
    # Test Embedding
    print("\n--- Testing Embedding (gemini-embedding-001 with 1536 dims) ---")
    embed_model = 'models/gemini-embedding-001'
    text = "This is a test sentence for embedding."
    
    # documentation suggests output_dimensionality might be supported in newer SDK versions
    # or via task_type configuration. Let's try passing it to embed_content.
    try:
        embedding = genai.embed_content(
            model=embed_model, 
            content=text,
            output_dimensionality=1536
        )
        vec = embedding['embedding']
        print(f"Embedding generated. Length: {len(vec)}")
    except Exception as e:
        print(f"Error with output_dimensionality: {e}")
        # Fallback check default length
        embedding = genai.embed_content(model=embed_model, content=text)
        vec = embedding['embedding']
        print(f"Default Embedding generated. Length: {len(vec)}")    
except Exception as e:
    print(f"Error during Gemini Test: {e}")
