"""Answers a question about one or more companies with a group of AutoGen agents."""
import argparse
import os

import autogen
from dotenv import load_dotenv

from execution import agent_tools

load_dotenv()

DEFAULT_QUESTION = (
    "Look for complaints or negative feedback in the Instagram comments. "
    "List the comment text, username and like count for each."
)

ANALYST_PROMPT = """You are the analyst for {company}. You only report what the database contains about {company}.

Tables for run_sql_query (PostgreSQL, read only):
- news (company_name, title, date, url, summary, content)
- jobs (company_name, title, location, date_posted, published_at, url, description, salary_info)
- instagram_posts (id, username, caption, likes_count, comments_count, timestamp, post_url)
- instagram_comments (post_id, username, comment_text, likes_count, timestamp); post_id refers to instagram_posts.id

Rules:
- Counts, dates, sorting and exact records: write a SQL query.
- Topics, trends and opinions: use the semantic search tools.
- Always filter by your company: company_name = '{company}', or username ILIKE '%{company}%' for Instagram.
- Add LIMIT 10 or less when you select rows.
- If a query fails, read the error, correct the query and try again.
- If the database has no answer, say so. Do not guess.

When you are done, state the result and write: "Orchestrator, I have completed my analysis."
"""

ORCHESTRATOR_PROMPT = """You coordinate a team of company analysts: {analysts}.
1. Give each task to the analyst of the company it is about.
2. If several companies are compared, pass the reports to ComparisonAgent.
3. Write the final answer for the user, based only on the reports.
End your final answer with the word TERMINATE.
"""

COMPARISON_PROMPT = """You compare the reports of the company analysts.
Point out differences and common trends and use a Markdown table where it helps.
Do not fetch data and do not add facts that are not in the reports.
"""

TOOLS = {
    "run_sql_query": "Run a read-only SQL query on the database.",
    "search_news": "Find news by a word in the title.",
    "search_jobs": "Find jobs by a word in the title.",
    "get_instagram_summary": "Latest Instagram posts with their most liked comments.",
    "semantic_search_news": "Find news about a topic.",
    "semantic_search_jobs": "Find jobs by skill, technology or theme.",
    "semantic_search_comments": "Find Instagram comments by meaning, e.g. complaints or praise.",
}


def build_llm_config() -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is missing in .env")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
    return {
        "config_list": [{"api_type": "google", "model": model, "api_key": api_key}],
        "temperature": 0.1,
        "timeout": 120,
    }


def is_final(message: dict) -> bool:
    return "TERMINATE" in (message.get("content") or "")


def create_analyst(company: str, llm_config: dict, executor: autogen.ConversableAgent) -> autogen.AssistantAgent:
    """Create the analyst of one company. The analyst chooses a tool, the executor runs it."""
    analyst = autogen.AssistantAgent(
        name=f"{''.join(filter(str.isalnum, company))}Analyst",
        system_message=ANALYST_PROMPT.format(company=company),
        llm_config=llm_config,
    )
    for name, description in TOOLS.items():
        autogen.register_function(
            getattr(agent_tools, name), caller=analyst, executor=executor, name=name, description=description
        )
    return analyst


def build_team(companies: list, llm_config: dict) -> tuple:
    user_proxy = autogen.UserProxyAgent(
        name="UserProxy",
        code_execution_config=False,  # the agents may call the tools above, but never run code
        human_input_mode="NEVER",
        max_consecutive_auto_reply=10,
        is_termination_msg=is_final,
    )
    analysts = [create_analyst(company, llm_config, user_proxy) for company in companies]
    orchestrator = autogen.AssistantAgent(
        name="Orchestrator",
        system_message=ORCHESTRATOR_PROMPT.format(analysts=", ".join(a.name for a in analysts)),
        llm_config=llm_config,
    )
    comparison = autogen.AssistantAgent(name="ComparisonAgent", system_message=COMPARISON_PROMPT, llm_config=llm_config)
    chat = autogen.GroupChat(
        agents=[user_proxy, orchestrator, comparison, *analysts],
        messages=[],
        max_round=15,
        speaker_selection_method="auto",
    )
    manager = autogen.GroupChatManager(groupchat=chat, llm_config=llm_config, is_termination_msg=is_final)
    return user_proxy, manager


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", default=DEFAULT_QUESTION)
    parser.add_argument("--company", action="append", help="company name as stored in the database; can be repeated")
    args = parser.parse_args()

    user_proxy, manager = build_team(args.company or ["Adobe"], build_llm_config())
    user_proxy.initiate_chat(manager, message=args.question)


if __name__ == "__main__":
    main()
