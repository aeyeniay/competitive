"""
Tools for the analysts. Each tool returns text, because the result goes back into the chat.
Errors are returned as text too, so that an agent can correct its query and try again.
"""
from typing import Annotated

from execution.db_manager import get_supabase_client
from execution.embeddings import embed

Company = Annotated[str, "Company name"]
Keyword = Annotated[str, "Word or part of a word in the title"]
Topic = Annotated[str, "Topic or question in natural language"]


def check_sql(query: str) -> str:
    """Return the query without a trailing semicolon, or raise ValueError. The database enforces the real limits."""
    query = query.strip().rstrip(";").strip()
    if not query.lower().startswith(("select", "with")):
        raise ValueError("Only SELECT queries are allowed.")
    if ";" in query:
        raise ValueError("Only one statement is allowed.")
    return query


def run_sql_query(query: Annotated[str, "One PostgreSQL SELECT statement"]) -> str:
    try:
        query = check_sql(query)
        rows = get_supabase_client().rpc("execute_sql", {"query_text": query}).execute().data
    except Exception as e:
        return f"Query error: {e}"
    return f"{len(rows)} rows:\n{rows}" if rows else "The query returned no rows."


def _search_titles(table: str, columns: str, company: str, keyword: str) -> str:
    try:
        rows = (
            get_supabase_client().table(table).select(columns)
            .eq("company_name", company).ilike("title", f"%{keyword}%").limit(10).execute().data
        )
    except Exception as e:
        return f"Database error: {e}"
    return _as_list(rows, f"Nothing found in {table} for {company} with '{keyword}'.")


def _semantic_search(function: str, company: str, query: str, threshold: float) -> str:
    try:
        rows = get_supabase_client().rpc(function, {
            "query_embedding": embed(query, "retrieval_query"),
            "match_threshold": threshold,
            "match_count": 5,
            "filter_company": company,
        }).execute().data
    except Exception as e:
        return f"Search error: {e}"
    return _as_list(rows, f"Nothing relevant found for {company} about '{query}'.")


def _as_list(rows: list, empty: str) -> str:
    if not rows:
        return empty
    lines = []
    for row in rows:
        row = dict(row)
        if "similarity" in row:
            row["similarity"] = f"{row['similarity']:.0%}"
        lines.append("- " + "; ".join(f"{key}: {value}" for key, value in row.items() if value is not None))
    return "\n".join(lines)


def search_news(company_name: Company, keyword: Keyword) -> str:
    return _search_titles("news", "title, date, url", company_name, keyword)


def search_jobs(company_name: Company, keyword: Keyword) -> str:
    return _search_titles("jobs", "title, location, url", company_name, keyword)


def semantic_search_news(company_name: Company, query: Topic) -> str:
    return _semantic_search("match_news", company_name, query, 0.5)


def semantic_search_jobs(company_name: Company, query: Topic) -> str:
    return _semantic_search("match_jobs", company_name, query, 0.5)


def semantic_search_comments(company_name: Company, query: Topic) -> str:
    return _semantic_search("match_instagram_comments", company_name, query, 0.6)


def get_instagram_summary(company_name: Company) -> str:
    try:
        db = get_supabase_client()
        posts = (
            db.table("instagram_posts").select("id, caption, likes_count, comments_count, timestamp")
            .ilike("username", f"%{company_name}%").order("timestamp", desc=True).limit(5).execute().data
        )
        if not posts:
            return f"No Instagram posts found for {company_name}."
        lines = []
        for post in posts:
            lines.append(
                f"- {post['timestamp']}: {(post['caption'] or '')[:80]} "
                f"({post['likes_count']} likes, {post['comments_count']} comments)"
            )
            comments = (
                db.table("instagram_comments").select("comment_text, likes_count")
                .eq("post_id", post["id"]).order("likes_count", desc=True).limit(2).execute().data
            )
            lines += [f"    - {c['comment_text']} ({c['likes_count']} likes)" for c in comments]
        return "\n".join(lines)
    except Exception as e:
        return f"Database error: {e}"
