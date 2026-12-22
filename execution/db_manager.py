"""Supabase connection."""
import os
from functools import lru_cache

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()


@lru_cache(maxsize=1)
def get_supabase_client() -> Client:
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    if not url or not key:
        raise ValueError("SUPABASE_URL or SUPABASE_KEY is missing in .env")
    return create_client(url, key)


def save_rows(table: str, rows: list, key: str) -> int:
    """Insert rows or update existing ones. Rows without a key and duplicates in the batch are left out."""
    unique = {row[key]: row for row in rows if row.get(key)}
    if unique:
        get_supabase_client().table(table).upsert(list(unique.values()), on_conflict=key).execute()
    return len(unique)
