"""
Collects public data with Apify and stores it in Supabase.

Usage:
  python -m execution.scrape news https://news.example.com/news --company Example --limit 10
  python -m execution.scrape jobs "Example" --limit 20
  python -m execution.scrape instagram example --limit 30
  python -m execution.scrape comments
"""
import argparse
import re
from datetime import datetime, timedelta
from urllib.parse import urlparse

from execution.apify_wrapper import run_actor
from execution.db_manager import get_supabase_client, save_rows

NEWS_MAX_AGE_DAYS = 60
FILE_ENDINGS = (".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip")
DATE_PATTERNS = [
    (r"\b\d{4}-\d{2}-\d{2}\b", "%Y-%m-%d"),
    (r"\b\d{1,2}/\d{1,2}/\d{4}\b", "%m/%d/%Y"),
    (r"\b[A-Z][a-z]+ \d{1,2}, \d{4}\b", "%B %d, %Y"),
]


def find_date(content: str, url: str):
    """Publication date from the start of the text, or else from a URL such as /2026/01/"""
    for pattern, date_format in DATE_PATTERNS:
        for text in re.findall(pattern, content[:2000]):
            try:
                return datetime.strptime(text, date_format)
            except ValueError:
                continue
    match = re.search(r"/(\d{4})/(\d{2})/", url)
    if match and 1 <= int(match[2]) <= 12:
        return datetime(int(match[1]), int(match[2]), 1)
    return None


def news_row(item: dict, company: str, cutoff: datetime):
    """Database row for an article, or None for index pages, files, old and undated pages"""
    url = item.get("url") or ""
    content = item.get("markdown") or item.get("text") or ""
    metadata = item.get("metadata") or {}
    if len(content) < 100 or not re.search(r"/\d{4}/", url) or urlparse(url).path.lower().endswith(FILE_ENDINGS):
        return None
    date = find_date(content, url)
    if not date or date < cutoff:
        return None
    return {
        "company_name": company,
        "title": item.get("title") or metadata.get("title"),
        "url": url,
        "date": date.date().isoformat(),
        "summary": metadata.get("description"),
        "content": content,
    }


def scrape_news(url: str, company: str, limit: int) -> int:
    items = run_actor("apify/website-content-crawler", {
        "startUrls": [{"url": url}],
        "includeUrlGlobs": [{"glob": f"{url.rstrip('/')}/**"}],
        "crawlerType": "playwright:adaptive",
        "htmlTransformer": "readableText",
        "saveMarkdown": True,
        "removeCookieWarnings": True,
        "maxCrawlDepth": 3,
        "maxCrawlPages": limit,
    })
    cutoff = datetime.now() - timedelta(days=NEWS_MAX_AGE_DAYS)
    rows = [row for item in items if (row := news_row(item, company, cutoff))]
    return save_rows("news", rows, "url")


def scrape_jobs(target: str, limit: int) -> int:
    """The target is a LinkedIn search URL or a keyword"""
    run_input = {"maxItems": limit, "publishedAt": "r2592000"}  # last 30 days
    if target.startswith("http"):
        run_input["startUrls"] = [{"url": target}]
    else:
        run_input["keyword"] = target
    items = run_actor("cheap_scraper/linkedin-job-scraper", run_input)
    return save_rows("jobs", [{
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
    } for item in items], "job_id")


def scrape_instagram(profile: str, limit: int) -> int:
    items = run_actor("apify/instagram-post-scraper", {
        "username": [profile],
        "resultsLimit": limit,
        "skipPinnedPosts": True,
        "onlyPostsNewerThan": "30 days",
    })
    return save_rows("instagram_posts", [{
        "post_id": item.get("id") or item.get("shortCode") or item.get("url"),
        "username": item.get("ownerUsername"),
        "full_name": item.get("ownerFullName"),
        "post_url": item.get("url"),
        "caption": item.get("caption"),
        "likes_count": item.get("likesCount"),
        "comments_count": item.get("commentsCount"),
        "timestamp": item.get("timestamp"),
    } for item in items], "post_id")


def normalize_url(url: str) -> str:
    """URL without query parameters and trailing slash, to match comments with posts"""
    parts = urlparse(url or "")
    return f"{parts.netloc}{parts.path}".rstrip("/")


def scrape_comments(limit: int) -> int:
    """Comments of the posts that are already in the database"""
    posts = get_supabase_client().table("instagram_posts").select("id, post_url").execute().data
    if not posts:
        return 0
    post_ids = {normalize_url(post["post_url"]): post["id"] for post in posts}
    items = run_actor("apify/instagram-comment-scraper", {
        "directUrls": [post["post_url"] for post in posts],
        "resultsLimit": limit,
        "isNewestComments": True,
        "includeNestedComments": False,
    })
    return save_rows("instagram_comments", [{
        "comment_id": item.get("id"),
        "post_id": post_ids[normalize_url(item.get("postUrl"))],
        "username": item.get("ownerUsername"),
        "comment_text": item.get("text"),
        "likes_count": item.get("likesCount", 0),
        "timestamp": item.get("timestamp"),
    } for item in items if normalize_url(item.get("postUrl")) in post_ids], "comment_id")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", choices=["news", "jobs", "instagram", "comments"])
    parser.add_argument("target", nargs="?", help="URL, keyword or profile; not needed for comments")
    parser.add_argument("--company", help="company name to store with the news")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()

    if args.source != "comments" and not args.target:
        parser.error("a target is required")
    if args.source == "news":
        if not args.company:
            parser.error("--company is required for news")
        count = scrape_news(args.target, args.company, args.limit)
    elif args.source == "jobs":
        count = scrape_jobs(args.target, args.limit)
    elif args.source == "instagram":
        count = scrape_instagram(args.target, args.limit)
    else:
        count = scrape_comments(args.limit)
    print(f"{count} rows saved")


if __name__ == "__main__":
    main()
