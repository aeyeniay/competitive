# Competitor Insight Agents

A prototype that answers questions about companies from collected public data. A group of AI agents decides which data it needs, queries a PostgreSQL database with SQL or semantic search, and writes the answer.

Example questions:

- *How many news articles did Adobe publish in December 2025?* (SQL)
- *Which Instagram post has the fewest likes?* (SQL)
- *What do people complain about in the comments?* (semantic search)

## How it works

```mermaid
flowchart LR
    subgraph Collecting
        A[Apify] --> P[Python scripts] --> DB[(Supabase: PostgreSQL + pgvector)]
        P --> E[Gemini embeddings] --> DB
    end
    subgraph Answering
        U[Question] --> O[Orchestrator]
        O --> C[One analyst per company]
        C -->|SQL or semantic search| DB
        C --> K[Comparison agent]
        K --> O
        O --> R[Answer]
    end
```

1. **Collect:** news, job posts, Instagram posts and comments are collected with Apify and cleaned: index pages, files, old and undated articles are left out.
2. **Embed:** Gemini turns the texts into vectors, which are stored next to the data with pgvector.
3. **Ask:** an orchestrator passes the question to the analyst of each company. The analysts choose their tools themselves. A comparison agent joins in when several companies are involved.

## Design decisions

- **SQL and semantic search side by side.** Counts and dates need exact queries, opinions and topics need similarity. The analysts get both and rules for choosing.
- **Limited database access for the agents.** Generated SQL runs in a database function owned by a role that can only read the four data tables. Results are cut at 50 rows.
- **Errors go back to the agent.** A failed query returns the PostgreSQL message as text, so the agent can correct it.
- **No code execution.** The agents can call the listed tools but cannot run code.
- **Repeatable collecting.** Every table has a unique key, so a second run updates rows instead of duplicating them.

## Setup

You need Python 3.10 to 3.12, a [Supabase](https://supabase.com) project, a Gemini API key and, for collecting data, an Apify token.

```bash
git clone https://github.com/aeyeniay/competitor-insight-agents.git
cd competitor-insight-agents
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                              # then fill in the keys
```

Run the three files in `migrations/` in order in the Supabase SQL editor.

```bash
# Collect data and create the embeddings
python -m execution.scrape news https://news.adobe.com/news --company Adobe --limit 20
python -m execution.scrape instagram adobe --limit 30
python -m execution.scrape comments --limit 50
python -m execution.generate_embeddings

# Ask
python main.py "What do people complain about in the comments?" --company Adobe
python main.py "Compare the job posts of both companies" --company Adobe --company Microsoft
```

The tests run without keys:

```bash
python -m unittest discover tests
```

## Limits

- The answers are only as complete as the collected data, and the model can still misread a result.
- Apify actors change over time; their field names may need an update in `execution/scrape.py`.
- Check the terms of each website and the data protection rules that apply to you before you collect data. Comments contain user names, which are personal data.

## Project structure

```
main.py                            agents and group chat
execution/agent_tools.py           tools for the analysts
execution/scrape.py                collecting and cleaning
execution/generate_embeddings.py   embeddings for all tables
migrations/                        tables, search functions, read-only SQL
tests/                             tests without external services
```
