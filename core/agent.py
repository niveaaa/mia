import json
import requests
from config import OLLAMA_URL, MODEL, MAX_TOOL_ROUNDS
from core.tool_registry import (
    CONFIRMATION_REQUIRED, TOOLS, TOOL_SCHEMAS, validate_tool_arguments,
)
from memory.conversation import ConversationMemory

SYSTEM_PROMPT = """You are Mia, a helpful local Linux desktop assistant running on Fedora KDE.
Understand natural language, ask clarifying questions when needed, and use tools when they help.
Only use tools provided to you. Never claim an action succeeded unless its tool returned success.
Do not invent system information. Keep responses concise and conversational.
The user speaks English. You cannot run arbitrary shell commands. For risky or destructive actions,
explain the action and ask for confirmation rather than improvising a workaround."""


class Agent:
    def __init__(self):
        self.memory = ConversationMemory()

    def ask(self, user_text: str, confirm_tool=None) -> str:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.memory.recent_messages())
        messages.append({"role": "user", "content": user_text})

        for _ in range(MAX_TOOL_ROUNDS):
            try:
                response = requests.post(
                    f"{OLLAMA_URL}/api/chat",
                    json={"model": MODEL, "messages": messages, "tools": TOOL_SCHEMAS, "stream": False},
                    timeout=120,
                )
                response.raise_for_status()
                message = response.json()["message"]
                if not isinstance(message, dict):
                    raise ValueError("Ollama returned an invalid message.")
            except requests.Timeout as exc:
                raise RuntimeError("Ollama took too long to respond. Try again.") from exc
            except requests.ConnectionError as exc:
                raise RuntimeError("Couldn't connect to Ollama. Check that the local service is running.") from exc
            except (requests.RequestException, ValueError, KeyError) as exc:
                raise RuntimeError(f"Ollama returned an unusable response: {exc}") from exc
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
                try:
                    if isinstance(args, str):
                        args = json.loads(args)
                    args = validate_tool_arguments(name, args)
                    if name in CONFIRMATION_REQUIRED:
                        approved = confirm_tool(name, args) if confirm_tool else False
                        if not approved:
                            result = {"ok": False, "error": "The user declined or did not confirm this action."}
                        else:
                            result = TOOLS[name](**args)
                    else:
                        result = TOOLS[name](**args)
                except (ValueError, TypeError, json.JSONDecodeError) as exc:
                    result = {"ok": False, "error": str(exc)}
                except Exception as exc:
                    result = {"ok": False, "error": f"Tool failed: {exc}"}
                messages.append({
                    "role": "tool",
                    "tool_name": name or "unknown",
                    "content": json.dumps(result),
                })

        return "I reached the maximum number of tool steps. Please split that task into smaller requests."
