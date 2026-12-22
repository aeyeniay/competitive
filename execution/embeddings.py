"""Gemini embeddings for the semantic search."""
import os

import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

MODEL = "models/gemini-embedding-001"
DIMENSIONS = 1536  # must match the vector columns in migrations/001_schema.sql


def embed(content, task_type: str):
    """Embed one text (returns a vector) or a list of texts (returns a list of vectors)"""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing in .env")
    genai.configure(api_key=api_key)
    result = genai.embed_content(model=MODEL, content=content, task_type=task_type, output_dimensionality=DIMENSIONS)
    return result["embedding"]
