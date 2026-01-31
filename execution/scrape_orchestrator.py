import sys
import os
import re
from datetime import datetime, timedelta
# Add parent directory to path to import modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from execution.apify_wrapper import run_actor
from execution.utils import save_json

# Map task types to Apify Actors and default inputs
ACTOR_MAPPING = {
    "scrape_news": {
        "actor_id": "apify/website-content-crawler",
        "input_template": {
            "crawlerType": "playwright:adaptive",
            "htmlTransformer": "readableText",
            "saveMarkdown": True,
            "removeCookieWarnings": True,
            "removeElementsCssSelector": """nav, footer, script, style, noscript, svg, img[src^='data:'],
[role="alert"], [role="banner"], [role="dialog"], [role="alertdialog"],
[role="region"][aria-label*="skip" i], [aria-modal="true"]""",
            "maxCrawlDepth": 2,
            "maxCrawlPages": 10
        }
    },
    "scrape_jobs": {
        "actor_id": "cheap_scraper/linkedin-job-scraper", 
        "input_template": {
             "keywords": "", # Default
             "locationId": "92000000", # Worldwide or specific geoId
             "datePosted": "pastMonth",
             "limit": 10
        }
    },
    "scrape_instagram": {
        "actor_id": "apify/instagram-post-scraper",
        "input_template": {
            "resultsLimit": 100,
            "skipPinnedPosts": True,
            "searchType": "hashtag", # Ignored if username provided
            "onlyPostsNewerThan": "30 days"
        }
    }
}

def orchestrate_scrape(task_type, url, limit=10):
    print(f"Orchestrating {task_type} for {url} with limit {limit}")
    
    if task_type not in ACTOR_MAPPING:
        raise ValueError(f"Unknown task type: {task_type}")
    
    config = ACTOR_MAPPING[task_type]
    actor_id = config["actor_id"]
    run_input = config["input_template"].copy()
    
    # Customize input based on task
    if task_type == "scrape_instagram":
        # Handle username input (url or plain username)
        if "instagram.com" in url:
            # Extract username from URL if possible, or pass as direct URL if supported
            # The actor supports "username": ["handle", "url"]
            run_input["username"] = [url]
        else:
            run_input["username"] = [url]
            
        run_input["resultsLimit"] = limit # User can override default 100
        if "searchType" in run_input: del run_input["searchType"]
        
    elif task_type == "scrape_jobs":
         # cheap_scraper specific params
         run_input["maxItems"] = limit
         run_input["publishedAt"] = "r2592000" # Ensure 1 month filter
         # Remove old keys if present in default
         if "limit" in run_input: del run_input["limit"]
         if "datePosted" in run_input: del run_input["datePosted"]
         
         if url.startswith("http"):
             # Actor likely expects 'startUrls' as a list of objects
             run_input["startUrls"] = [{"url": url}]
             # If a URL is provided, we might not need 'keyword', removing it to be safe
             if "keyword" in run_input: del run_input["keyword"]
         else:
             run_input["keyword"] = url
             if "startUrls" in run_input: del run_input["startUrls"]
          
         
    elif task_type == "scrape_news":
        # Website crawler
        run_input["startUrls"] = [{"url": url}]
        run_input["maxCrawlPages"] = limit
        
        # Restrict to sub-paths to avoid drifting to homepages
        # e.g. https://news.adobe.com/news -> https://news.adobe.com/news/*
        if "news" in url or "blog" in url or "press" in url:
             # STRICT MODE: Only allow the main page and article pages (which usually start with year)
             # This prevents following pagination links like ?page=2 etc.
             base_glob = url.rstrip('/')
             # Relaxed glob to ensure we find links, filtering will happen in Python loop
             run_input["includeUrlGlobs"] = [{"glob": f"{base_glob}/**"}]
             run_input["maxCrawlDepth"] = 3

    try:
        # If testing with existing file, skip scraping if file exists and we are in test mode (optional, but here we just scrape)
        
        results = run_actor(actor_id, run_input)
        
        # Save to .tmp
        filename = f".tmp/{task_type}_results.json"
        save_json(results, filename)
        print(f"Results saved to {filename}")
        
        # --- Supabase Insertion ---
        from execution.db_manager import insert_data
        
        if task_type == "scrape_jobs":
            # Map fields for Jobs table
            db_data = []
            for item in results:
                db_data.append({
                    "job_id": item.get("jobId"),
                    "title": item.get("jobTitle") or item.get("title"),
                    "company_name": item.get("companyName"),
                    "location": item.get("location"),
                    "date_posted": item.get("postedTime"),
                    "published_at": item.get("publishedAt"),
                    "url": item.get("jobUrl") or item.get("applyUrl"),
                    "description": item.get("jobDescription") or item.get("description"),
                    "salary_info": item.get("salaryInfo"),
                    "applications_count": item.get("applicationsCount"),
                    "contract_type": item.get("contractType"),
                    "experience_level": item.get("experienceLevel"),
                    "work_type": item.get("workType"),
                    "sector": item.get("sector"),
                    "poster_full_name": item.get("posterFullName"),
                    "poster_profile_url": item.get("posterProfileUrl"),
                    "company_id": item.get("companyId"),
                    "apply_url": item.get("applyUrl"),
                    "apply_type": item.get("applyType")
                    # description_embedding skipped
                })
            
            if db_data:
                # Deduplicate by job_id to avoid "ON CONFLICT DO UPDATE command cannot affect row a second time"
                unique_db_data = {item['job_id']: item for item in db_data}.values()
                print(f"Inserting {len(unique_db_data)} unique jobs into Supabase (deduplicated from {len(db_data)})...")
                # job_id is unique in new schema
                insert_data("jobs", list(unique_db_data), on_conflict="job_id")
                print("Insertion complete.")
                
        elif task_type == "scrape_news":
            # Map fields for News table
            # Crawler returns: markdown, metadata, title, url
            db_data = []
            cutoff_date = datetime.now() - timedelta(days=60)
            
            for item in results:
                # Skip items with little content (likely index pages or broken scraps)
                content = item.get("markdown") or item.get("text")
                if not content or len(content) < 100:
                    continue
                    
                url = item.get("url")
                
                # --- EXCLUSION FILTERS ---
                # 1. Skip the main listing page (exact match or normalized)
                # We can check if it matches the input 'url' passed to the function, but simpler to check specific patterns
                if url == "https://news.adobe.com/news" or url.rstrip("/") == "https://news.adobe.com/news":
                    print(f"Skipping index page: {url}")
                    continue
                    
                # 2. Strict Article Pattern Check
                # Adobe news articles generally follow /news/YYYY/MM/...
                # If the URL doesn't contain a 4-digit year, it's likely a tag page, category, or index.
                if not re.search(r'/\d{4}/', url):
                    print(f"Skipping non-article URL (no year): {url}")
                    continue

                # 3. Binary Extension Check
                # Skip images, PDFs, zips
                if any(url.lower().endswith(ext) or f"{ext}?" in url.lower() for ext in ['.png', '.jpg', '.jpeg', '.gif', '.pdf', '.zip']):
                     print(f"Skipping binary file: {url}")
                     continue

                title = item.get("title") or item.get("metadata", {}).get("title")
                summary = item.get("metadata", {}).get("description") or item.get("description")
                
                # --- DATE EXTRACTION & FILTERING ---
                extracted_date = None
                
                # 1. Try finding date in content (First 2000 chars)
                # Patterns: MM/DD/YYYY, YYYY-MM-DD, Month DD, YYYY
                content_head = content[:2000]
                
                patterns = [
                    r'(\d{1,2})/(\d{1,2})/(\d{4})',       # 01/21/2026
                    r'(\d{4})-(\d{2})-(\d{2})',           # 2026-01-21
                    r'([A-Z][a-z]+)\s(\d{1,2}),\s(\d{4})' # January 21, 2026
                ]
                
                for pat in patterns:
                    if extracted_date: break
                    match = re.search(pat, content_head)
                    if match:
                        try:
                            groups = match.groups()
                            if len(groups) == 3:
                                if pat.startswith(r'([A-Z]'): # Month name
                                    # Parse "January 21, 2026"
                                    date_str = f"{groups[0]} {groups[1]} {groups[2]}"
                                    extracted_date = datetime.strptime(date_str, "%B %d %Y")
                                elif len(groups[0]) == 4: # YYYY-MM-DD
                                    extracted_date = datetime(int(groups[0]), int(groups[1]), int(groups[2]))
                                else: # MM/DD/YYYY
                                    extracted_date = datetime(int(groups[2]), int(groups[0]), int(groups[1]))
                        except ValueError:
                            pass

                # 2. Example fallback: Try URL pattern /YYYY/MM/
                if not extracted_date and url:
                    url_match = re.search(r'/(\d{4})/(\d{2})/', url)
                    if url_match:
                        y, m = map(int, url_match.groups())
                        # Default to 1st, but warn
                        extracted_date = datetime(y, m, 1)
                        print(f"Warning: Using fallback URL date (Day=1) for {url}")

                # 3. Use Metadata if available and no other date found
                if not extracted_date:
                    meta_date = item.get("metadata", {}).get("date") or item.get("date")
                    if meta_date:
                        try:
                            # Attempt to parse ISO string "2026-01-21T..."
                            if isinstance(meta_date, str):
                                extracted_date = datetime.fromisoformat(meta_date.replace('Z', '+00:00'))
                        except:
                            pass

                # --- FILTERING ---
                # Should we include this item?
                # If we found a date
                if extracted_date:
                    if extracted_date < cutoff_date:
                        print(f"Skipping old news: {extracted_date.date()} - {title}")
                        continue
                else:
                    # No date found. 
                    # If strict, skip. If permissive, keep.
                    # Given the user wants "Recent 60 days", skipping unknown is safer for quality.
                    # But Adobe URLs usually have date. If regex missed, maybe it's not a news article.
                    # Let's log and skip mostly.
                    # But to be safe against regex failure, let's include but log warning?
                    # User requested: "1 araliktan itibaren... alalim sadece". Implies filtering.
                    # I will skip if no date is found to ensure quality.
                    print(f"Skipping undated item: {url}")
                    continue

                db_data.append({
                    "company_name": "Adobe", 
                    "title": title,
                    "url": url,
                    "date": extracted_date.isoformat(), # Save the extracted valid date
                    "summary": summary,
                    "content": content
                })
             
            if db_data:
                 print(f"Inserting {len(db_data)} news items into Supabase...")
                 # News table doesn't have a unique ID yet in schema aside from PK. 
                 # We risk duplicates if run multiple times. adding on_conflict if url is unique?
                 # Schema doesn't enforce unique url currently.
                 insert_data("news", db_data)
                 print("Insertion complete.")

        elif task_type == "scrape_instagram":
            # Schema: post_id, username, full_name, post_url, caption, likes_count, comments_count, first_comment, timestamp
             db_data = []
             for item in results:
                # Try to extract shortcode from URL if ID is missing (e.g. https://www.instagram.com/p/CODE/)
                post_url = item.get("url", "")
                shortcode = item.get("shortCode") 
                if not shortcode and "/p/" in post_url:
                    try:
                        shortcode = post_url.split("/p/")[1].split("/")[0]
                    except:
                        shortcode = post_url # Fallback
                
                post_id = item.get("id") or shortcode or post_url
                 
                db_data.append({
                    "post_id": post_id,
                    "username": item.get("ownerUsername"),
                    "full_name": item.get("ownerFullName"),
                    "post_url": item.get("url"),
                    "caption": item.get("caption"),
                    "likes_count": item.get("likesCount"),
                    "comments_count": item.get("commentsCount"),
                    "first_comment": item.get("firstComment"),
                    "timestamp": item.get("timestamp")
                    # caption_embedding skipped
                })
             
             if db_data:
                 print(f"Inserting {len(db_data)} instagram posts into Supabase...")
                 insert_data("instagram_posts", db_data, on_conflict="post_id")
                 print("Insertion complete.")
                 
        return filename
        
    except Exception as e:
        print(f"Error in orchestrate_scrape: {e}")
        return None

if __name__ == "__main__":
    # Example usage: python execution/scrape_orchestrator.py scrape_news https://example.com 5
    if len(sys.argv) < 3:
        print("Usage: python scrape_orchestrator.py <task_type> <url> [limit]")
    else:
        task = sys.argv[1]
        url = sys.argv[2]
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 10
        orchestrate_scrape(task, url, limit)
