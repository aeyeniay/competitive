# Scrape Company News Directive

**Goal**: Extract the latest news articles from a target company's news page.

## Inputs
- `url`: The URL of the company's news or press release page.
- `limit`: Number of news items to retrieve (Default: 10).

## Execution Tool
- Script: `execution/scrape_orchestrator.py`
- Action: `scrape_news`
- Apify Actor: `apify/website-content-crawler` (or similar generic scraper, configured to look for article patterns)
    - *Note*: Since the user mentioned "news link", we might need a generic web scraper or a specific news scraper. For now, we will use a generic crawler and try to extract metadata.
    - *Refinement*: The user wants specific "last 10 news". A generic crawler might be too broad. We will assume the script uses a suitable actor or logic to parse the list.

## Output Format (JSON)
```json
[
  {
    "title": "Title of the news",
    "url": "Link to the full article",
    "date": "YYYY-MM-DD",
    "summary": "Brief summary or excerpt"
  }
]
```

## Validation Rules
- Must have at least `title` and `url`.
- `date` should be normalized if possible.
