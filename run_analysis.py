import os
import json
import google.generativeai as genai
from execution import agent_tools
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)

print("--- Manual Analysis Started ---")
print("1. Searching for 'Artificial Intelligence' jobs...")

# 1. Retrieve Data
# We search for slightly different terms to get broad coverage
results_ai = agent_tools.semantic_search_jobs(company_name="Adobe", query="Artificial Intelligence")
results_ml = agent_tools.semantic_search_jobs(company_name="Adobe", query="Machine Learning")

# Combine results (deduplicate by job_id if possible, but results are text)
# Detailed retrieval usually returns string representation.
# Let's assume it returns a list or string. 
# agent_tools.semantic_search_jobs returns a STRING summary.

combined_data = f"Search Results for AI:\n{results_ai}\n\nSearch Results for ML:\n{results_ml}"

print(f"2. Data Retrieved ({len(combined_data)} chars). Analyzing with Gemini...")

# 2. Analyze with Gemini
model = genai.GenerativeModel("models/gemini-3-pro-preview")

prompt = f"""
You are an expert HR Data Analyst.
Analyze the following job postings related to AI/ML at Adobe.

Job Data:
{combined_data}

Task:
1. Identify the most frequently requested technologies, programming languages, and tools.
2. List them with approximate counts (e.g. "Python: mentioned in 5 jobs").
3. Summarize the key trends.

Output Format: Markdown.
"""

response = model.generate_content(prompt)

print("\n--- Analysis Result ---\n")
print(response.text)
print("\n-----------------------")
