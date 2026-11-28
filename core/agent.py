import json
import requests
from config import OLLAMA_URL, MODEL, MAX_TOOL_ROUNDS
from core.tool_registry import TOOLS, TOOL_SCHEMAS
from memory.conversation import ConversationMemory

SYSTEM_PROMPT = """You are NOVA, a helpful local Linux desktop assistant running on Fedora KDE.
Understand natural language, ask clarifying questions when needed, and use tools when they help.
Only use tools provided to you. Never claim an action succeeded unless its tool returned success.
Do not invent system information. Keep responses concise and conversational.
The user speaks English. You cannot run arbitrary shell commands. For risky or destructive actions,
explain the action and ask for confirmation rather than improvising a workaround."""


class Agent:
    def __init__(self):
        self.memory = ConversationMemory()

    def ask(self, user_text: str) -> str:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.memory.recent_messages())
        messages.append({"role": "user", "content": user_text})

        for _ in range(MAX_TOOL_ROUNDS):
            response = requests.post(
                f"{OLLAMA_URL}/api/chat",
                json={"model": MODEL, "messages": messages, "tools": TOOL_SCHEMAS, "stream": False},
                timeout=120,
            )
            response.raise_for_status()
            message = response.json()["message"]
            messages.append(message)

            calls = message.get("tool_calls", [])
            if not calls:
                answer = message.get("content", "I couldn't generate a response.")
                self.memory.add_turn(user_text, answer)
                return answer

            for call in calls:
                fn = call.get("function", {})
                name = fn.get("name")
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    args = json.loads(args)
                tool = TOOLS.get(name)
                if not tool:
                    result = {"ok": False, "error": "Tool is not registered."}
                else:
                    try:
                        result = tool(**args)
                    except Exception as exc:
                        result = {"ok": False, "error": str(exc)}
                messages.append({
                    "role": "tool",
                    "tool_name": name or "unknown",
                    "content": json.dumps(result),
                })

        return "I reached the maximum number of tool steps. Please split that task into smaller requests."
