import os
import autogen
from dotenv import load_dotenv
from execution import agent_tools
# REMOVED: from execution.gemini_client import GeminiClient  # Using AutoGen's native Gemini client

load_dotenv()

# --- Configuration ---
# AutoGen's Native Gemini Configuration (using api_type: "google")
# Reference: autogen/oai/gemini.py documentation
config_list = [
    {
        "api_type": "google",  # This tells AutoGen to use its built-in GeminiClient
        "model": "gemini-2.0-flash",  # Standard model name without 'models/' prefix
        "api_key": os.getenv("GEMINI_API_KEY"),
    }
]

llm_config = {
    "config_list": config_list,
    "temperature": 0.1,
    "timeout": 120,
}

# --- Dynamic Agent Factory ---

def create_competitor_agent(company_name: str) -> autogen.AssistantAgent:
    """
    Creates a dedicated agent for a specific competitor.
    The agent is equipped with tools to search specifically for that company's data.
    """
    agent_name = f"{company_name}Analyst"
    
    system_message = f"""You are the Lead Analyst for {company_name}.
    Your sole responsibility is to provide accurate data and insights about {company_name}.
    
    You have direct Read-Only SQL access to the company's database.
    
    ### Tools available to you:
    1. **run_safe_sql_query(query)**: EXECUTE ANY SQL QUERY to answer questions.
       - Use for: Counting, Filtering, Sorting, Aggregating.
       - Tables you can query:
         - `news` (company_name, title, date, url, content)
         - `jobs` (company_name, title, location, date_posted, url, salary_info)
         - `instagram_posts` (username, caption, likes_count, comments_count, timestamp, post_url)
         - `instagram_comments` (post_id, comment_text, likes_count)
       - Example: "SELECT count(*) FROM news WHERE company_name='{company_name}' AND date > '2024-01-01'"
       - Note: For `instagram_posts`, ALWAYS use `ILIKE` for username (e.g. WHERE username ILIKE '%{company_name}%') as data is lowercase.
       
    2. **semantic_search_jobs(company_name, query)**: Findings trends/skills.
    3. **semantic_search_news(company_name, query)**: Finding topics.
    4. **semantic_search_comments(company_name, query)**: Finding sentiment/feedback in comments.
    5. **search_jobs(company_name, keyword)**: Finding specific titles.
    
    ### Strategy:
    - If the user asks for **counts, dates, comparisons, or specific records**, WRITE A SQL QUERY using `run_safe_sql_query`.
    - If the user asks for **trends, insights, or abstract concepts**, use `semantic_search_...` tools.
    - Always filter SQL queries by `company_name = '{company_name}'`.
    - **CRITICAL**: Always use `LIMIT 10` (or less) for SELECT queries returning rows. Never fetch all data without a limit.
    
    IMPORTANT: Once you have the answer, state it clearly and explicitly say: "Orchestrator, I have completed my analysis."
    """
    
    agent = autogen.AssistantAgent(
        name=agent_name,
        system_message=system_message,
        llm_config=llm_config,
    )
    
    # Register Tools (Lambda wrapper to pre-fill company_name)
    # We register the generic function, but the System Prompt instructs the agent to pass the correct company_name.
    # Alternatively, we could partial() the function, but AutoGen handles arguments well.
    
    autogen.agentchat.register_function(
        agent_tools.search_news,
        caller=agent,
        executor=user_proxy,
        name="search_news",
        description=f"Search for {company_name} news.",
    )
    
    autogen.agentchat.register_function(
        agent_tools.search_jobs,
        caller=agent,
        executor=user_proxy,
        name="search_jobs",
        description=f"Search for {company_name} jobs.",
    )
    
    autogen.agentchat.register_function(
        agent_tools.get_instagram_summary,
        caller=agent,
        executor=user_proxy,
        name="get_instagram_summary",
        description=f"Get {company_name} Instagram activity.",
    )

    autogen.agentchat.register_function(
        agent_tools.run_safe_sql_query,
        caller=agent,
        executor=user_proxy,
        name="run_safe_sql_query",
        description=f"Run a SQL query to get data about {company_name}.",
    )
    
    autogen.agentchat.register_function(
        agent_tools.semantic_search_jobs,
        caller=agent,
        executor=user_proxy,
        name="semantic_search_jobs",
        description=f"Semantically search {company_name} jobs (e.g. 'AI roles'). Use this for better results than search_jobs.",
    )

    autogen.agentchat.register_function(
        agent_tools.semantic_search_news,
        caller=agent,
        executor=user_proxy,
        name="semantic_search_news",
        description=f"Semantically search {company_name} news. Use this to find specific topics in articles.",
    )

    autogen.agentchat.register_function(
        agent_tools.semantic_search_comments,
        caller=agent,
        executor=user_proxy,
        name="semantic_search_comments",
        description=f"Semantically search {company_name} Instagram comments for sentiment/feedback.",
    )


    # Removed semantic_search_social as it's not implemented yet
    
    return agent

# --- Static Agents ---

user_proxy = autogen.UserProxyAgent(
    name="User_Proxy",
    system_message="Admin. Approve plans. Type 'TERMINATE' to end.",
    code_execution_config={"work_dir": ".tmp", "use_docker": False},
    human_input_mode="NEVER", 
    max_consecutive_auto_reply=10,
    is_termination_msg=lambda x: "TERMINATE" in x.get("content", ""),
)

orchestrator = autogen.AssistantAgent(
    name="Orchestrator",
    system_message="""You are the Strategic Leader of the Competitive Insight Swarm.
    Your goal is to answer the user's high-level questions by coordinating your analysts.
    
    You have a team of Competitor Analysts (e.g., AdobeAnalyst) and a ComparisonAgent.
    
    Workflow:
    1. Understand the Request.
    2. Delegate data gathering to the relevant Competitor Analyst(s).
       - Example: "AdobeAnalyst, report on recent AI news."
    3. If comparison is needed, send the gathered data to ComparisonAgent.
    4. Synthesize the final answer for the user.
    5. IMPORTANT: You MUST append the word 'TERMINATE' to your final response to end the chat.
    """,
    llm_config=llm_config,
)

comparison_agent = autogen.AssistantAgent(
    name="ComparisonAgent",
    system_message="""You are the Cross-Functional Comparator.
    You receive raw data reports from multiple Competitor Analysts.
    Your job is to:
    1. Identify trends across companies.
    2. Create comparison tables (Markdown).
    3. Highlight competitive advantages or gaps.
    4. Provide data-driven insights (e.g., "Company A is hiring aggressively in AI while Company B is cutting costs").
    
    Do NOT fetch data yourself. rely on the reports provided by Analysts.
    """,
    llm_config=llm_config,
)

# --- Swarm Initialization ---

if __name__ == "__main__":
    print("Initializing Competitive Insight Swarm (Dynamic Squad)...")
    
    # 1. Spawning Agents (Simulating a multi-tenant setup)
    # In a real app, this list comes from the user's dashboard
    target_companies = ["Adobe"] 
    
    competitor_agents = []
    for company in target_companies:
        print(f"Spawning Agent for: {company}")
        agent = create_competitor_agent(company)
        competitor_agents.append(agent)
    
    # 2. Setup Group Chat
    all_agents = [user_proxy, orchestrator, comparison_agent] + competitor_agents
    
    # AutoGen's native Gemini client (api_type: "google") is auto-registered
    # No need for manual register_model_client calls

    groupchat = autogen.GroupChat(
        agents=all_agents,
        messages=[],
        max_round=15,
        speaker_selection_method="auto"  # Restored to auto for intelligent routing
    )
    
    manager = autogen.GroupChatManager(groupchat=groupchat, llm_config=llm_config)
    
    # 3. Mission
    user_query = "Analyze the Instagram comments for Adobe. Look for complaints or negative feedback. Provide the comment text, username, and like count for each."
    
    # 4. Initiate Chat via GroupChatManager
    user_proxy.initiate_chat(
        manager,
        message=user_query,
    )
