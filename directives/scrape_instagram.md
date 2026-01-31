# Scrape Instagram Directive

**Goal**: Extract the latest posts and comments from a target company's Instagram profile.

## Inputs
- `url`: The URL of the Instagram profile.
- `limit`: Number of posts to retrieve (Default: 10).

## Execution Tool
- Script: `execution/scrape_orchestrator.py`
- Action: `scrape_instagram`
- Apify Actor: `apify/instagram-scraper`

## Output Format (JSON)
```json
[
  {
    "post_url": "URL of the post",
    "caption": "Caption text",
    "likes_count": 123,
    "comments_count": 45,
    "timestamp": "ISO Date",
    "comments": [
      {
        "text": "Comment text",
        "username": "user",
        "timestamp": "ISO Date"
      }
    ]
  }
]
```

## Validation Rules
- Check for `post_url` and `caption`.
- Ensure comments are lists.
