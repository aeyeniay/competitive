import os
import sys
from typing import List, Dict, Any
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from execution.db_manager import get_supabase_client

# Initialize Supabase
supabase = get_supabase_client()

# Default limit for searches
DEFAULT_LIMIT = 5

def search_news(company_name: str, keyword: str = None, limit: int = 5) -> str:
    # ... (Keep existing search_news)
    pass

# ... (We will use replace_file_content carefully to insert imports at top and function at bottom)
# Actually, I should use multi_replace or just replace chunks. 
# Since I'm in "replace_file_content", I will do it in two steps or careful blocks.
genai.configure(api_key=os.getenv("GEMINI_API_KEY")) # Assuming GEMINI_API_KEY env var

# Model check
EMBEDDING_MODEL = "models/gemini-embedding-001"
EMBEDDING_DIM = 1536

def search_news(company_name: str, keyword: str = None, limit: int = 5) -> str:
    """
    Search for news articles for a specific company.
    Args:
        company_name: Name of the company (e.g. 'Adobe').
        keyword: Optional keyword to filter titles.
        limit: Max results.
    """
    try:
        query = supabase.table("news").select("date, title, summary, url").eq("company_name", company_name).order("date", desc=True).limit(limit)
        
        if keyword:
            query = query.or_(f"title.ilike.%{keyword}%,summary.ilike.%{keyword}%")
            
        result = query.execute()
        
        if not result.data:
            return f"No news found for {company_name}."
            
        report = f"Found {len(result.data)} News Items for {company_name}:\n"
        for item in result.data:
            report += f"- [{item['date']}] {item['title']}\n  Summary: {item['summary']}\n  Link: {item['url']}\n"
            
        return report
    except Exception as e:
        return f"Error searching news: {str(e)}"

def search_jobs(company_name: str, keyword: str = None, limit: int = 5) -> str:
    """
    Search for job postings for a specific company.
    Args:
        company_name: Name of the company.
    """
    try:
        # Schema uses: title, location, published_at (timestamp), url, company_name
        query = supabase.table("jobs").select("title, location, published_at, url").limit(limit)
        
        # company_name column exists in schema
        query = query.eq("company_name", company_name) 
        
        if keyword:
            query = query.ilike("title", f"%{keyword}%")
            
        result = query.execute()
        
        if not result.data:
            return f"No jobs found for {company_name}."
            
        report = f"Found {len(result.data)} Job Postings for {company_name}:\n"
        for item in result.data:
            # Handle potential None for date
            date_str = item.get('published_at') or "N/A"
            report += f"- {item['title']} ({item['location']})\n  Date: {date_str}\n  Link: {item['url']}\n"
        return report
    except Exception as e:
        return f"Error searching jobs: {str(e)}"

def get_instagram_summary(company_name: str = None, limit: int = 5) -> str:
    """
    Get recent Instagram posts. 
    Args:
        company_name: Optional filter if table supports it.
    """
    try:
        # Instagram posts table usually has 'owner_username' or similar if multiple accounts.
        # For this demo, we assume the table holds the target company's posts.
        posts = supabase.table("instagram_posts") \
            .select("id, caption, timestamp, url, likes_count, comments_count") \
            .order("timestamp", desc=True) \
            .limit(limit) \
            .execute()
            
        if not posts.data:
            return "No Instagram posts found."
            
        report = f"Recent {len(posts.data)} Instagram Posts:\n"
        
        for post in posts.data:
            caption_preview = post['caption'][:100] + "..." if post['caption'] else "No Caption"
            report += f"\nPost: {caption_preview}\n  Stats: {post['likes_count']} Likes, {post['comments_count']} Comments\n"
            
            # Fetch comments for this post
            comments = supabase.table("instagram_comments") \
                .select("text") \
                .eq("post_id", post['id']) \
                .limit(3) \
                .execute()
                
            if comments.data:
                report += "  Top Comments:\n"
                for c in comments.data:
                    report += f"    - {c['text'][:100]}\n"
        
        return report
    except Exception as e:
        return f"Error fetching Instagram data: {str(e)}"

def semantic_search_jobs(company_name: str, query: str, limit: int = 5) -> str:
    """
    Perform a semantic search on job descriptions using vector embeddings.
    Args:
        company_name: Name of the company.
        query: Natural language query (e.g., "Generative AI roles").
        limit: Max results.
    """
    try:
        # 1. Generate embedding for the query using Gemini with explicit dimensionality
        result = genai.embed_content(
            model=EMBEDDING_MODEL,
            content=query,
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=EMBEDDING_DIM
        )
        query_vector = result['embedding']
        
        # 2. Call Supabase RPC
        # Note: 'match_jobs' function must be created in Supabase first (via SQL)
        rpc_params = {
            "query_embedding": query_vector,
            "match_threshold": 0.3, # Adjust based on testing
            "match_count": limit,
            "filter_company": company_name
        }
        
        result = supabase.rpc("match_jobs", rpc_params).execute()
        
        if not result.data:
            return f"No relevant jobs found for '{query}' at {company_name}."
            
        report = f"Found {len(result.data)} Semantically Relevant Jobs for {company_name} (Query: '{query}'):\n"
        for item in result.data:
            similarity = round(item.get('similarity', 0) * 100, 1)
            report += f"- {item['title']} (Match: {similarity}%)\n  Link: {item['url']}\n"
            
        return report
    except Exception as e:
        return f"Error performing semantic search: {str(e)}"

def semantic_search_news(company_name: str, query: str, limit: int = 5) -> str:
    """
    Perform a semantic search on news articles.
    Args:
        company_name: Name of the company.
        query: Search query.
    """
    try:
        result = genai.embed_content(
            model=EMBEDDING_MODEL,
            content=query,
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=EMBEDDING_DIM
        )
        query_vector = result['embedding']
        
        rpc_params = {
            "query_embedding": query_vector,
            "match_threshold": 0.3,
            "match_count": limit,
            "filter_company": company_name
        }
        
        result = supabase.rpc("match_news", rpc_params).execute()
        
        if not result.data:
            return f"No relevant news found for '{query}' at {company_name}."
            
        report = f"Found {len(result.data)} Semantically Relevant News for {company_name}:\n"
        for item in result.data:
            similarity = round(item.get('similarity', 0) * 100, 1)
            report += f"- [{item['date']}] {item['title']} (Match: {similarity}%)\n  Link: {item['url']}\n"
            
        return report
    except Exception as e:
        return f"Error performing news semantic search: {str(e)}"

def semantic_search_social(company_name: str, query: str, limit: int = 5) -> str:
    """
    Perform a semantic search on Instagram posts (captions).
    """
    try:
        result = genai.embed_content(
            model=EMBEDDING_MODEL,
            content=query,
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=EMBEDDING_DIM
        )
        query_vector = result['embedding']
        
        # Note: company_name logic depends on if we map company to username. 
        # For this demo, we assume the table contains relevant data.
        rpc_params = {
            "query_embedding": query_vector,
            "match_threshold": 0.3,
            "match_count": limit
        }
        
        result = supabase.rpc("match_instagram_posts", rpc_params).execute()
        
        if not result.data:
            return f"No relevant social posts found for '{query}'."
            
        report = f"Found {len(result.data)} Relevant Instagram Posts:\n"
        for item in result.data:
            similarity = round(item.get('similarity', 0) * 100, 1)
            caption = item['caption'][:100] + "..." if item['caption'] else "No Caption"
            report += f"- {caption} (Likes: {item['likes_count']}, Match: {similarity}%)\n  Link: {item['url']}\n"
            
        return report
    except Exception as e:
        return f"Error performing social semantic search: {str(e)}"
