"""
Creates the missing embeddings.

Usage: python -m execution.generate_embeddings [jobs|news|instagram_posts|instagram_comments ...]
Without arguments all tables are processed.
"""
import sys
import time

from execution.db_manager import get_supabase_client
from execution.embeddings import embed

BATCH_SIZE = 50
FETCH_LIMIT = 500  # rows per table and run
DELAY = 4.5  # seconds between requests, for the free tier rate limit

# table: (vector column, text columns, maximum number of characters)
TABLES = {
    "jobs": ("description_embedding", ["title", "description"], 30000),
    "news": ("content_embedding", ["title", "summary", "content"], 30000),
    "instagram_posts": ("caption_embedding", ["caption"], 30000),
    "instagram_comments": ("comment_embedding", ["comment_text"], 8000),
}


def build_text(row: dict, columns: list, max_chars: int) -> str:
    return "\n".join(row[column] for column in columns if row.get(column)).strip()[:max_chars]


def process_table(table: str) -> int:
    """Embed the rows of one table that have no vector yet; returns the number of updated rows"""
    vector_column, columns, max_chars = TABLES[table]
    db = get_supabase_client()
    rows = (
        db.table(table).select(", ".join(["id", *columns])).is_(vector_column, "null").limit(FETCH_LIMIT).execute().data
    )
    items = [(row["id"], text) for row in rows if (text := build_text(row, columns, max_chars))]
    done = 0
    for start in range(0, len(items), BATCH_SIZE):
        batch = items[start:start + BATCH_SIZE]
        if start:
            time.sleep(DELAY)
        try:
            vectors = embed([text for _, text in batch], "retrieval_document")
        except Exception as e:
            print(f"{table}: batch at row {start} failed: {e}")
            if "429" in str(e):
                print("Rate limit reached, waiting 60 seconds")
                time.sleep(60)
            continue  # the rows stay without a vector and are picked up by the next run
        for (row_id, _), vector in zip(batch, vectors):
            db.table(table).update({vector_column: vector}).eq("id", row_id).execute()
            done += 1
    print(f"{table}: {done} of {len(items)} rows embedded")
    return done


if __name__ == "__main__":
    selected = sys.argv[1:] or list(TABLES)
    unknown = [name for name in selected if name not in TABLES]
    if unknown:
        raise SystemExit(f"Unknown table: {', '.join(unknown)}. Choose from: {', '.join(TABLES)}")
    for name in selected:
        process_table(name)
