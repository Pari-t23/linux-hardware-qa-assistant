import json
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

from assistant.capabilities import get_system_capabilities
from assistant.executor import execute_system_tool
from assistant.tools_schema import HARDWARE_TOOLS

load_dotenv()

class HardwareAssistantAgent:
    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY not found in .env file.")
        self.client = genai.Client(api_key=api_key)
        self.capabilities = get_system_capabilities()
        self.history: list[types.Content] = []
        self.cached_specs: dict = {}

        self.system_instruction = (
            "You are a precise, security-hardened Local Linux Hardware Q&A Assistant. "
            f"System Environment Info: {json.dumps(self.capabilities)}. "
            "RULES:\n"
            "1. NEVER guess or hallucinate hardware specifications. Always invoke the provided read-only system tools first.\n"
            "2. Base your answer SOLELY on the JSON returned by tools. If a field is 'Unknown' or missing due to permissions, "
            "explicitly say 'I cannot determine this detail from available system data' and explain why.\n"
            "3. Answer in clear, concise plain language. When answering RAM upgrade questions, calculate free capacity "
            "(maximum_supported_capacity minus installed RAM) and mention free slots.\n"
            "4. Support multi-turn follow-up questions (e.g., 'and what about the GPU?') using conversation history."
        )

    def ask(self, user_query: str) -> tuple[str, list[str]]:
        """Processes a user query, invokes safe tools if needed, and returns (final_answer, tools_called)."""
        self.history.append(
            types.Content(role="user", parts=[types.Part.from_text(text=user_query)])
        )
        tools_called = []

        while True:
            response = self.client.models.generate_content(
                model="gemini-3.5-flash",
                contents=self.history,
                config=types.GenerateContentConfig(
                    system_instruction=self.system_instruction,
                    tools=HARDWARE_TOOLS,
                    temperature=0.1,
                ),
            )

            candidate_content = response.candidates[0].content
            self.history.append(candidate_content)

            function_calls = [
                part.function_call for part in candidate_content.parts if part.function_call
            ]

            if not function_calls:
                return response.text or "No response generated.", tools_called

            tool_response_parts = []
            for fc in function_calls:
                tool_name = fc.name
                tools_called.append(tool_name)
                result_json = execute_system_tool(tool_name, dict(fc.args or {}))
                self.cached_specs[tool_name] = result_json

                tool_response_parts.append(
                    types.Part.from_function_response(
                        name=tool_name,
                        response={"result": result_json},
                    )
                )

            self.history.append(types.Content(role="user", parts=tool_response_parts))