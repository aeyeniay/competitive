import sys
import os
import json
from urllib.parse import urlparse

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from execution.apify_wrapper import run_actor
from execution.db_manager import get_supabase_client, insert_data

ACTOR_ID = "apify/instagram-comment-scraper" # Or "SbK00X0JYCPblD2wp"
# Using the ID provided by user for safety if the named one differs
ACTOR_ID_SPECIFIC = "SbK00X0JYCPblD2wp"

def normalize_url(url):
    """Remove query parameters for cleaner matching"""
    if not url: return ""
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}{p.path}"

def run_comment_scraper():
    supabase = get_supabase_client()
    
    # 1. Fetch existing posts to get URLs
    print("Fetching posts from Supabase...")
    response = supabase.table("instagram_posts").select("id, post_url").execute()
    posts = response.data
    
    if not posts:
        print("No posts found in instagram_posts table.")
        return

    # Create a map for quick lookup: normalized_url -> database_id
    url_map = {normalize_url(p["post_url"]): p["id"] for p in posts}
    target_urls = list(url_map.keys()) # These are already normalized from DB (assuming DB has clean URLs, or we clean them)
    # Actually, let's use the explicit URLs from DB for the actor input
    input_urls = [p["post_url"] for p in posts]

    print(f"Found {len(input_urls)} posts. Starting scraper...")

    # 2. Run Apify Actor
    run_input = {
        "directUrls": input_urls,
        "resultsLimit": 50, # User requested 50
        "isNewestComments": True,
        "includeNestedComments": False
    }
    
    # Run actor
    try:
        results = run_actor(ACTOR_ID_SPECIFIC, run_input)
    except Exception as e:
        print(f"Error running actor: {e}")
        return

    if not results:
        print("No comments found.")
        return

    print(f"Scraper finished. Found {len(results)} total comments/items.")
    
    # 3. Process and Insert
    db_data = []
    
    for item in results:
        # The item usually contains 'postUrl' telling us which post it belongs to
        # We need to match this back to our DB ID
        
        post_url_raw = item.get("postUrl")
        if not post_url_raw:
            continue
            
        norm_url = normalize_url(post_url_raw)
        
        # Try to find the DB ID
        # Note: Scraper might return slightly different URL format (http vs https, trailing slash)
        # We try exact match first
        
        post_db_id = url_map.get(norm_url)
        
        # If not found, try varying slash
        if not post_db_id:
             if norm_url.endswith("/"):
                 post_db_id = url_map.get(norm_url[:-1])
             else:
                 post_db_id = url_map.get(norm_url + "/")
        
        if not post_db_id:
            # Fallback: check if any DB url contains the shortcode
            # This is slow but safer
            # (Skipping complex fallback for now for speed, relying on normalization)
            print(f"Warning: Could not match comment to DB post. URL: {post_url_raw}")
            continue

        db_data.append({
            "post_id": post_db_id,
            "username": item.get("ownerUsername"),
            "comment_text": item.get("text"),
            "likes_count": item.get("likesCount", 0),
            "timestamp": item.get("timestamp")
            # comment_embedding skipped for now
        })
        
    if db_data:
        print(f"Inserting {len(db_data)} comments into Supabase...")
        # We don't have a unique ID for comments in the schema yet (unless we added one?)
        # The schema has 'id' PK but no unique constraint on content.
        # insert_data uses upsert. If we don't assume unique keys, we should just insert?
        # db_manager defaults to upsert. Without on_conflict, it acts like insert (unless ID provided).
        # We are not providing 'id', so it will insert new rows.
        # CAUTION: If we run this multiple times, we might duplicate comments.
        # For this batch, it's fine.
        insert_data("instagram_comments", db_data)
        print("Insertion complete.")
    else:
        print("No valid data to insert (matching failed or empty results).")

if __name__ == "__main__":
    run_comment_scraper()
