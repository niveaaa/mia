import json

from config import CLOUD_INCLUDE_HISTORY, HISTORY_CONTEXT_TURNS, LLM_PROVIDER, MAX_TOOL_ROUNDS
from core.execution_engine import ToolExecutionEngine
from core.tool_registry import TOOL_SPECS
from memory.conversation import ConversationMemory
from providers.manager import create_provider

SYSTEM_PROMPT = """You are Mia, a helpful natural-language Linux assistant for Fedora KDE.
Plan actions carefully, use only the registered tools, and inspect tool results before continuing.
Never claim an action succeeded unless its result confirms success. Never invent system information.
Do not ask for or attempt arbitrary shell execution. Keep responses clear and concise."""


class Agent:
    def __init__(self, memory=None, provider_factory=create_provider, execution_engine=None):
        self.memory = memory or ConversationMemory()
        self.provider_factory = provider_factory
        self.execution_engine = execution_engine or ToolExecutionEngine()

    def ask(self, user_text: str, confirm_tool=None, provider=None, model=None) -> str:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        selected_name = (provider or LLM_PROVIDER).lower()
        if selected_name == "ollama" or CLOUD_INCLUDE_HISTORY:
            messages.extend(self.memory.recent_messages(HISTORY_CONTEXT_TURNS))
        messages.append({"role": "user", "content": user_text})
        model_provider = self.provider_factory(provider, model)
        schemas = [spec.provider_schema() for spec in TOOL_SPECS.values()]

        for _round in range(MAX_TOOL_ROUNDS):
            response = model_provider.complete(messages, schemas)
            assistant_message = {
                "role": "assistant",
                "content": response.text or "",
                "provider_data": response.provider_data,
            }
            if not response.tool_calls:
                answer = response.text.strip() or "I couldn't generate a response."
                self.memory.add_turn(user_text, answer)
                return answer

            assistant_message["tool_calls"] = [{
                "id": call.call_id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            } for call in response.tool_calls]
            messages.append(assistant_message)

            for call in response.tool_calls:
                result = self.execution_engine.execute(call.name, call.arguments, confirm_tool)
                messages.append({
                    "role": "tool",
                    "tool_name": call.name or "unknown",
                    "tool_call_id": call.call_id,
                    "content": json.dumps(result, ensure_ascii=False),
                })
                if hasattr(self.memory, "record_tool_event"):
                    self.memory.record_tool_event(call.name or "unknown", call.arguments, result)

        return "I reached the maximum number of tool steps. Please split that task into smaller requests."
