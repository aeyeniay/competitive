import os
import math
import google.generativeai as genai
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

# --- Configuration ---
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Supabase credentials missing in .env")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
genai.configure(api_key=GEMINI_API_KEY)

# --- Embedding Helper ---
def get_embedding(text: str) -> list[float]:
    """Generates 1536-dim embedding for a query using Gemini."""
    model = "models/gemini-embedding-001" 
    
    # Gemini embedding fix for non-English queries or short text
    # In production, you might want to retry logic or improved cleaning.
    clean_text = text.replace("\n", " ")
    
    try:
        result = genai.embed_content(
            model=model,
            content=clean_text,
            task_type="retrieval_query",
            output_dimensionality=1536 # Force 1536 dimensions
        )
        return result['embedding']
    except Exception as e:
        print(f"Embedding Error: {e}")
        # Return dummy zero vector (not ideal but prevents crash)
        return [0.0] * 1536

# --- Tools for Agents ---

def search_news(company_name: str, keyword: str):
    """
    Searches for news headlines matching a keyword (Postgres Text Search).
    Use this for EXACT matches like "revenue", "CEO", "layoffs".
    """
    try:
        response = supabase.table("news") \
            .select("title", "date", "url") \
            .eq("company_name", company_name) \
            .ilike("title", f"%{keyword}%") \
            .limit(10) \
            .execute()
            
        data = response.data
        if not data:
            return f"No news found for {company_name} with keyword '{keyword}'."
            
        results = [f"- {item['title']} ({item.get('date', 'N/A')})" for item in data]
        return "\n".join(results)
    except Exception as e:
        return f"Database Error: {e}"

def search_jobs(company_name: str, keyword: str):
    """
    Searches for job titles matching a keyword.
    """
    try:
        response = supabase.table("jobs") \
            .select("title", "location", "url") \
            .eq("company_name", company_name) \
            .ilike("title", f"%{keyword}%") \
            .limit(10) \
            .execute()
            
        data = response.data
        if not data:
            return f"No jobs found for {company_name} with keyword '{keyword}'."
            
        results = [f"- {item['title']} ({item.get('location', 'Remote')})" for item in data]
        return "\n".join(results)
    except Exception as e:
        return f"Database Error: {e}"

def get_instagram_summary(company_name: str):
    """
    Fetches the latest Instagram posts and comments summary.
    """
    try:
        # Get last 5 posts
        posts = supabase.table("instagram_posts") \
            .select("caption", "likes_count", "comments_count", "timestamp", "id") \
            .eq("company_name", company_name) \
            .order("timestamp", desc=True) \
            .limit(5) \
            .execute()
            
        if not posts.data:
            return f"No Instagram data found for {company_name}."
            
        summary = f"Latest Instagram Activity for {company_name}:\n"
        for p in posts.data:
            summary += f"\nPost ({p['timestamp']}): {p['caption'][:50]}...\n"
            summary += f"Likes: {p['likes_count']}, Comments: {p['comments_count']}\n"
            
            # Fetch top 2 comments for this post
            comments = supabase.table("instagram_comments") \
                .select("comment_text", "likes_count") \
                .eq("post_id", p['id']) \
                .order("likes_count", desc=True) \
                .limit(2) \
                .execute()
                
            if comments.data:
                summary += "Top Comments:\n"
                for c in comments.data:
                    summary += f"  - {c['comment_text']} ({c['likes_count']} likes)\n"
                    
        return summary
    except Exception as e:
        return f"Database Error: {e}"

def semantic_search_jobs(company_name: str, query: str, limit: int = 5):
    """
    Semantically searches for jobs using vector embeddings.
    USE THIS FIRST for finding technologies, skills, or trends.
    """
    print(f">>>>>>>> EXECUTING FUNCTION semantic_search_jobs...")
    print(f"Input arguments: {{'company_name': '{company_name}', 'query': '{query}', 'limit': {limit}}}")
    embedding = get_embedding(query)
    
    try:
        # Hybrid search: Match company AND semantic similarity
        # We assume a Postgres function 'match_jobs' exists (created via migration)
        response = supabase.rpc(
            "match_jobs",
            {
                "query_embedding": embedding,
                "match_threshold": 0.5, # Similarity threshold
                "match_count": limit,
                "filter_company": company_name
            }
        ).execute()
        
        matches = response.data
        if not matches:
            return f"No relevant jobs found for {company_name} regarding '{query}'."
            
        result_text = f"Found {len(matches)} Semantically Relevant Jobs for {company_name} (Query: '{query}'):\n"
        for i, doc in enumerate(matches):
            relevance = doc.get('similarity', 0) * 100
            # Note: RPC usually returns columns from the table, so check column names there too
            # Assuming match_jobs returns title, url, etc.
            result_text += f"- {doc.get('title', 'No Title')} (Match: {relevance:.1f}%)\n"
            result_text += f"  Link: {doc.get('url', 'No URL')}\n"
            
        return result_text

    except Exception as e:
        print(f"Error in semantic_search_jobs: {e}")
        return []

def semantic_search_news(company_name: str, query: str, limit: int = 5):
    """
    Semantically searches for news related to the company using vector embeddings.
    USE THIS for finding specific topics in news (e.g. "acquisitions", "lawsuits", "new products").
    """
    embedding = get_embedding(query)
    
    try:
        # Hybrid search: Match company AND semantic similarity
        response = supabase.rpc(
            "match_news",
            {
                "query_embedding": embedding,
                "match_threshold": 0.5, # Lower threshold for news to get broader results
                "match_count": limit,
                "filter_company": company_name
            }
        ).execute()
        
        matches = response.data
        if not matches:
            return f"No relevant news found for {company_name} regarding '{query}'."
            
        result_text = f"Found {len(matches)} Semantically Relevant News for {company_name} (Query: '{query}'):\n"
        for i, doc in enumerate(matches):
            relevance = doc.get('similarity', 0) * 100
            # Parse published_date if available
            date_str = doc.get('date', 'Unknown Date')
            
            result_text += f"- {doc.get('title', 'No Title')} (Match: {relevance:.1f}%)\n"
            result_text += f"  Date: {date_str}\n"
            result_text += f"  Link: {doc.get('url', 'No URL')}\n"
            
        return result_text

    except Exception as e:
        print(f"Error in semantic_search_news: {e}")
        return []

def run_safe_sql_query(query: str):
    """
    Executes a READ-ONLY SQL query on the database.
    USE THIS TOOL for counting, filtering by date, sorting, or aggregating data.
    
    Allowed Tables: 'news', 'jobs', 'instagram_posts', 'instagram_comments'
    Allowed Commands: SELECT only.
    
    Examples:
    - "SELECT count(*) FROM news WHERE company_name = 'Adobe' AND date >= '2024-12-01'"
    - "SELECT title, date FROM news WHERE company_name = 'Adobe' ORDER BY date DESC LIMIT 5"
    - "SELECT avg(likes_count) FROM instagram_posts WHERE company_name = 'Adobe'"
    """
    print(f">>>>>>>> EXECUTING SQL: {query}")
    
    # 1. Safety Checks
    normalized_query = query.strip().lower()
    if not normalized_query.startswith("select"):
        return "Error: Only SELECT queries are allowed."
    
    forbidden_keywords = ["update", "delete", "drop", "insert", "alter", "grant", "create", "truncate"]
    for word in forbidden_keywords:
        if f" {word} " in f" {normalized_query} ": # Check constraints
            return f"Error: The operation '{word}' is not allowed. Read-only access."

    # 2. Execution via RPC 'execute_sql' (We need to create this function in Supabase)
    # Since supabase-py doesn't allow raw SQL directly, relying on a secure RPC is standard.
    # If RPC is missing, we can try to parse simple SELECTs or fallback.
    # CHALLENGE: Supabase JS library and Python library differ. Dynamic querying is hard without an RPC.
    
    # Let's try raw_sql via postgrest if available, or assume we must create the RPC.
    # For now, let's implement the 'execute_sql' RPC call assuming we will create it in migration.
    try:
        response = supabase.rpc("execute_sql", {"query_text": query}).execute()
        
        # If RPC missing (error), we can't run dynamic SQL easily.
        # But wait! We promised "Schema Aware".
        
        # NOTE: If we can't do raw SQL, the agent's flexibility is limited.
        # We MUST ensure the database has this RPC. I will add a migration task for it.
        pass
        
        if not response.data:
            return "Query executed successfully but returned no results."
        
        # Format results as string
        results = response.data
        if isinstance(results, list):
            return f"Query Results ({len(results)} rows):\n{results}"
        return str(results)

    except Exception as e:
        return f"Database Execution Error: {e}\nHint: Ensure the SQL syntax is correct for PostgreSQL."

def semantic_search_comments(company_name: str, query: str, limit: int = 5):
    """
    Semantically searches for Instagram comments.
    USE THIS for finding sentiment, specific types of feedback (e.g. "complaints", "praise").
    It returns the comment, the username, and the like count.
    """
    print(f">>>>>>>> EXECUTING FUNCTION semantic_search_comments...")
    embedding = get_embedding(query)
    
    try:
        # Calls the 'match_instagram_comments' RPC we created in migration
        response = supabase.rpc(
            "match_instagram_comments",
            {
                "query_embedding": embedding,
                "match_threshold": 0.6, # Slightly higher threshold for better relevance
                "match_count": limit,
                "filter_company": company_name
            }
        ).execute()
        
        matches = response.data
        if not matches:
            return f"No relevant comments found for {company_name} regarding '{query}'."
            
        result_text = f"Found {len(matches)} Relevant Comments for {company_name} (Query: '{query}'):\n"
        for i, doc in enumerate(matches):
            relevance = doc.get('similarity', 0) * 100
            result_text += f"- User: {doc.get('username', 'Unknown')}\n"
            result_text += f"  Comment: \"{doc.get('comment_text', '')}\"\n"
            result_text += f"  Likes: {doc.get('likes_count', 0)} (Match: {relevance:.1f}%)\n"
            
        return result_text

    except Exception as e:
        print(f"Error in semantic_search_comments: {e}")
        return f"Error: {e}. (Hint: Did you run the 'enable_comment_search.sql' migration?)"

