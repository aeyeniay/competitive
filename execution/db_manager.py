import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

url: str = os.getenv("SUPABASE_URL")
key: str = os.getenv("SUPABASE_KEY")

if not url or not key:
    print("Warning: SUPABASE_URL or SUPABASE_KEY not found.")

def get_supabase_client():
    if not url or not key:
        raise ValueError("Supabase credentials not set.")
    return create_client(url, key)

def insert_data(table_name, data, on_conflict=None):
    """
    Inserts data into a Supabase table.
    Data can be a dict (single row) or list of dicts (bulk).
    """
    supabase = get_supabase_client()
    try:
        # Use upsert to handle duplicates
        # on_conflict specifies which column(s) to check for uniqueness
        query = supabase.table(table_name).upsert(data, on_conflict=on_conflict) if on_conflict else supabase.table(table_name).upsert(data)
        response = query.execute()
        return response
    except Exception as e:
        print(f"Error inserting into {table_name}: {e}")
        raise e

if __name__ == "__main__":
    pass
