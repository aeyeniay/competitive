# Scrape Job Postings Directive

**Goal**: Extract the latest job postings from a target company's careers page (or LinkedIn jobs link).

## Inputs
- `url`: The URL of the job listing (e.g., LinkedIn Jobs page for the company).
- `limit`: Number of job items to retrieve (Default: 10).

## Execution Tool
- Script: `execution/scrape_orchestrator.py`
- Action: `scrape_jobs`
- Apify Actor: `bebity/linkedin-jobs-scraper`
    - If it's a direct website, use `apify/web-scraper`.

## Output Format (JSON)
```json
[
  {
    "title": "Job Title",
    "location": "Location",
    "date_posted": "YYYY-MM-DD",
    "url": "Link to apply"
  }
]
```

## Validation Rules
- Must have `title` and `url` and `location`.
