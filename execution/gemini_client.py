import os
import google.generativeai as genai
from types import SimpleNamespace
from typing import List, Dict, Any, Optional

class GeminiClient:
    def __init__(self, config: Dict[str, Any], **kwargs):
        print(f"DEBUG: GeminiClient Initializing with keys: {list(config.keys())}")
        self.api_key = config.get("api_key")
        if not self.api_key:
            self.api_key = os.getenv("GEMINI_API_KEY")
            
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is required")
            
        genai.configure(api_key=self.api_key)
        self.model_name = config.get("model", "models/gemini-3-pro-preview")
        self.model = genai.GenerativeModel(self.model_name)

    def create(self, output_keys=None, **kwargs):
        messages = kwargs.get("messages", [])
        print(f"DEBUG: GeminiClient.create received {len(messages)} messages. Kwargs: {list(kwargs.keys())}")
        
        if not messages:
             print("DEBUG: Empty messages, returning dummy response to prevent crash.")
             response_obj = SimpleNamespace()
             response_obj.choices = [
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="Ready to analyze.",
                        role="assistant",
                        function_call=None,
                    )
                )
             ]
             response_obj.model = self.model_name
             response_obj.usage = SimpleNamespace(prompt_tokens=0, completion_tokens=0, total_tokens=0)
             return response_obj
        
        # specific handling for 'system' messages which Gemini handles differently (system_instruction)
        # but for simplicity in chat, we can merge or pass as history.
        # Gemini API supports system_instruction in constructor, but here we are stateless per call mostly?
        # Actually AutoGen keeps state. We should construct the chat history.
        
        gemini_history = []
        system_instruction = None
        last_user_message = ""
        
        for msg in messages:
            role = msg.get("role")
            content = msg.get("content", "")
            
            if role == "system":
                system_instruction = content
            elif role == "user":
                gemini_history.append({"role": "user", "parts": [content]})
                last_user_message = content
            elif role == "assistant":
                gemini_history.append({"role": "model", "parts": [content]})
                
        # If there is a system instruction, we might need to instantiaite a new model with it
        # or prepend it. Gemini 1.5+ supports system_instruction.
        if system_instruction:
            self.model = genai.GenerativeModel(self.model_name, system_instruction=system_instruction)
        
        # Generate
        # We pass the history (excluding the very last message which is the trigger)
        # Actually genai.chat is better for history.
        
        # Validating messages structure for Gemini: It strictly alternates user/model.
        # AutoGen might send multiple user messages. We need to be careful.
        # Simple approach: Just concatenate everything into one prompt if stateless, 
        # OR use chat session. AutoGen usually sends the full history every time in 'messages'.
        
        # Stateless generation with full context is safer for generic adapters.
        # We will try to rely on generate_content with full list.
        # But `generate_content` expects list of Content objects.
        
        # Let's try to map strictly.
        # Note: Gemini 1.5/3 supports 'system' via 'system_instruction'.
        
        # Current logic: 
        # 1. Extract system prompt.
        # 2. Convert rest to valid history (merge consecutive same-role messages).
        
        sanitized_history = []
        if gemini_history:
             # Merge logic... implies simple iteration
             current_role = None
             current_parts = []
             
             for item in gemini_history:
                 role = item["role"]
                 text = item["parts"][0]
                 
                 if role == current_role:
                     current_parts.append(text)
                 else:
                     if current_role:
                         sanitized_history.append({"role": current_role, "parts": ["\n".join(current_parts)]})
                     current_role = role
                     current_parts = [text]
             
             if current_role:
                 sanitized_history.append({"role": current_role, "parts": ["\n".join(current_parts)]})
        
        # For generate_content, we pass the full history
        try:
            # We must ensure the last message is what we are responding to?
            # AutoGen sends usage: create(messages=[...]) -> response
            
            # Simple Hack: Just use `model.generate_content(contents=sanitized_history)`
            response = self.model.generate_content(sanitized_history)
            text_response = response.text
        except Exception as e:
            text_response = f"Error generating content: {str(e)}"

        # Mock OpenAI response object
        response_obj = SimpleNamespace()
        response_obj.choices = [
            SimpleNamespace(
                message=SimpleNamespace(
                    content=text_response,
                    role="assistant",
                    function_call=None, # Gemini supports function calling but complicated to map manually here.
                    # For this task, user wants basic LLM/Embedding usage. 
                    # If tools are needed, we need to map FunctionDeclaration.
                    # BUT `agent_tools` functions are registered in AutoGen. 
                    # AutoGen executes functions locally. The LLM simply suggests the call.
                    # Gemini needs to output JSON for function call?
                    # AutoGen parses the text response for function calls if we use standard prompts.
                    # If we use native function calling, we need to pass tools to Gemini.
                )
            )
        ]
        response_obj.model = self.model_name
        response_obj.usage = SimpleNamespace(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        
        return response_obj

    def message_retrieval(self, response):
        return [choice.message.content for choice in response.choices]

    def cost(self, response):
        return 0

    def get_usage(self, response):
        return {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
            "cost": 0,
            "model": response.model
        }
