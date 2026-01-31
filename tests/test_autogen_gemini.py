import os
import autogen
from execution.gemini_client import GeminiClient
from dotenv import load_dotenv

load_dotenv()

config_list = [
    {
        "model": "models/gemini-pro",
        "api_key": os.getenv("GEMINI_API_KEY"),
        "model_client_cls": "GeminiClient"
    }
]

llm_config = {
    "config_list": config_list,
}

agent = autogen.AssistantAgent(
    name="test_agent",
    llm_config=llm_config
)

# Register
agent.register_model_client(model_client_cls=GeminiClient)

user_proxy = autogen.UserProxyAgent(
    name="user_proxy",
    human_input_mode="NEVER",
    max_consecutive_auto_reply=1
)

print("Check if registered...")
# Hacky check if possible, or just run

try:
    user_proxy.initiate_chat(
        agent,
        message="Hello, say 'Gemini Working'.",
    )
except Exception as e:
    print(f"FAILED: {e}")
    import traceback
    traceback.print_exc()
