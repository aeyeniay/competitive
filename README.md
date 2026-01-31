# 🕵️‍♂️ Competitive Insight Swarm (CIS)

**CIS** is an advanced, autonomous Multi-Agent System designed for competitive intelligence analysis. It utilizes **Google Gemini** for reasoning and **Supabase (PostgreSQL)** for structured & vector data storage.

## 🚀 Key Features

*   **🧠 Schema-Aware Agents:** Agents understand the database structure and can autonomously write SQL queries.
*   **🛠️ Text-to-SQL:** Converts natural language questions (e.g., "How many news in Dec?") into safe SQL queries.
    *   *Self-Correction:* If a query fails (e.g., syntax error), the agent reads the error and fixes its own SQL.
*   **❤️ Hybrid Search (Semantic + SQL):** Combines vector search with metadata filtering.
    *   *Example:* "Find complaints (Semantic) in Adobe comments (SQL Filter)".
*   **🛡️ Safety & Stability:**
    *   Read-Only SQL access via RPC.
    *   Strict `LIMIT` enforcement to prevent token overflows.
    *   Anti-Loop mechanisms for concise answers.

---

## 🏗️ Architecture

The system follows a "Hub and Spoke" architecture with a central Orchestrator.

```mermaid
graph TD
    User[User] -->|Asks Question| Orch[🤖 Orchestrator]
    
    Orch -->|Delegates Task| Adobe[🕵️‍♂️ Adobe Analyst]
    Orch -->|Delegates Task| MS[🕵️‍♂️ Microsoft Analyst]
    
    subgraph "Knowledge Base (Supabase)"
        Adobe -->|Text-to-SQL| SQL[(SQL Database)]
        Adobe -->|Semantic Search| Vector[(Vector Store)]
        SQL -->|Returns Count/Date| Adobe
        Vector -->|Returns Sentiment/Topics| Adobe
    end
    
    Adobe -->|Report| Orch
    Orch -->|Synthesized Answer| User
```

## 🛠️ Tools & Capabilities

| Tool | Type | Description |
| :--- | :--- | :--- |
| **`run_safe_sql_query`** | **SQL** | Executes `SELECT` queries. Used for counting, dates, exact data. |
| **`semantic_search_comments`** | **Hybrid** | Vector search + Metadata filter. Used for Sentiment Analysis. |
| **`semantic_search_news`** | **Vector** | Finds news by topic/relevance. |
| **`search_jobs`** | **Keyword** | Standard keyword search for job titles. |

---

## 💻 How to Run

1.  **Activate Environment:**
    ```bash
    source venv/bin/activate
    ```

2.  **Run the Swarm:**
    ```bash
    python3 main.py
    ```

3.  **Configuring Query:**
    Edit `main.py` -> `user_query` variable to change the question.
    
    *Examples:*
    *   `"How many Adobe news were published in December 2025?"` (SQL)
    *   `"Find the Instagram post with the least likes."` (SQL + Logic)
    *   `"Analyze Instagram comments for complaints."` (Hybrid Search)

---

## 📂 Project Structure

```text
├── main.py                  # Entry Point (Agent Configuration & Orchestration)
├── execution/
│   └── agent_tools.py       # Tool Definitions (SQL & Vector wrappers)
├── migrations/              # Database Schemas & RPC Functions
│   ├── enable_agents_sql.sql    # Enables Text-to-SQL
│   └── enable_comment_search.sql # Enables Hybrid Search
└── archive/                 # Old debug scripts & logs
```
