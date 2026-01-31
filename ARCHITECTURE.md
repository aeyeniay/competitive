# Competitive Insight Swarm Architecture

## 1. Core Concept
A multi-agent competitive intelligence system designed to analyze specific competitors using **only** internal scraped data.

- **Strict Constraint:** NO external web search (Google/Bing) during analysis. Agents must rely solely on the Supabase database populated via Apify.
- **Scope:** 5 Target Companies (Competitors) + 1 Self-Company.

## 2. Methodology

### Phase 1: Data Ingestion (The Senses)
- **Input:** Specific URLs provided by the user (LinkedIn Jobs, News Feeds, Instagram Profiles).
- **Process:** 
  1. Apify Actors scrape the data.
  2. Scripts clean and vector-embed the text (Gemini Embeddings).
  3. Data stored in Supabase (PostgreSQL) with hybrid search capabilities (Text + Vector).

### Phase 2: The Agent Swarm (The Brain)
Each target company is assigned a dedicated **Specialist Agent**.

#### Agent Persona: "Competitor Analyst"
- **Knowledge:** Knows the exact database schema (tables: `news`, `jobs`, `instagram_posts`).
- **Capabilities:** 
  - Can execute SQL-like queries to aggregate data (Count, Filter by Date, Sort by Likes).
  - Can perform Semantic Search to find trends/topics.
- **Responsibility:** Answer ANY question regarding their assigned company based strictly on DB data.

#### Agent Persona: "Comparison Agent"
- **Role:** Aggregator.
- **Capabilities:** Queries multiple Competitor Analysts to build comparison tables.
- **Goal:** Benchmarking (e.g., "Compare Adobe's hiring volume vs. Our Company's").

## 3. Database Schema (Agent Awareness)
Agents are aware of the following structure:

- **`news`**: `company_name`, `title`, `date`, `content`
- **`jobs`**: `company_name`, `title`, `location`, `posted_at`, `applications_count`, `salary`
- **`instagram_posts`**: `company_name`, `caption`, `likes_count`, `comments_count`, `timestamp`

## 4. Workflows being implemented
- **Dynamic Querying:** Agents interpret natural language ("How many posts in December?") -> Generate SQL/Filter -> Execute Generic Tool.
- **Avoid Hardcoding:** Minimize specific functions (`get_december_news`) in favor of generic ones (`run_query`).
