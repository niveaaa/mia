import json
import requests
from config import (
    GEMINI_API_KEY, GEMINI_MODEL, LLM_PROVIDER, MODEL, OLLAMA_URL, MAX_TOOL_ROUNDS,
)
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

    def ask(self, user_text: str, confirm_tool=None, provider=None) -> str:
        selected_provider = (provider or LLM_PROVIDER).lower()
        if selected_provider == "gemini":
            return self._ask_gemini(user_text, confirm_tool)
        if selected_provider != "ollama":
            raise RuntimeError(f"Unknown model provider: {selected_provider}")
        return self._ask_ollama(user_text, confirm_tool)

    def _initial_messages(self, user_text):
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.memory.recent_messages())
        messages.append({"role": "user", "content": user_text})
        return messages

    def _execute_tool(self, name, args, confirm_tool):
        try:
            if isinstance(args, str):
                args = json.loads(args)
            args = validate_tool_arguments(name, args)
            if name in CONFIRMATION_REQUIRED:
                approved = confirm_tool(name, args) if confirm_tool else False
                if not approved:
                    return {"ok": False, "error": "The user declined or did not confirm this action."}
            return TOOLS[name](**args)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return {"ok": False, "error": str(exc)}
        except Exception as exc:
            return {"ok": False, "error": f"Tool failed: {exc}"}

    def _ask_ollama(self, user_text, confirm_tool):
        messages = self._initial_messages(user_text)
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
                result = self._execute_tool(name, args, confirm_tool)
                messages.append({
                    "role": "tool",
                    "tool_name": name or "unknown",
                    "content": json.dumps(result),
                })

        return "I reached the maximum number of tool steps. Please split that task into smaller requests."

    def _ask_gemini(self, user_text, confirm_tool):
        if not GEMINI_API_KEY:
            raise RuntimeError(
                "Gemini is selected, but GEMINI_API_KEY is not set. Add it to your environment or .env file."
            )

        history = self.memory.recent_messages()
        contents = [
            {
                "role": "user" if message["role"] == "user" else "model",
                "parts": [{"text": message["content"]}],
            }
            for message in history
        ]
        contents.append({"role": "user", "parts": [{"text": user_text}]})
        declarations = [
            {
                "name": item["function"]["name"],
                "description": item["function"]["description"],
                "parameters": item["function"]["parameters"],
            }
            for item in TOOL_SCHEMAS
        ]
        endpoint = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{GEMINI_MODEL}:generateContent"
        )

        for _ in range(MAX_TOOL_ROUNDS):
            try:
                response = requests.post(
                    endpoint,
                    headers={"x-goog-api-key": GEMINI_API_KEY},
                    json={
                        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                        "contents": contents,
                        "tools": [{"functionDeclarations": declarations}],
                    },
                    timeout=120,
                )
                response.raise_for_status()
                candidates = response.json().get("candidates", [])
                parts = candidates[0]["content"].get("parts", [])
                if not isinstance(parts, list):
                    raise ValueError("Gemini returned invalid response parts.")
            except requests.Timeout as exc:
                raise RuntimeError("Gemini took too long to respond. Try again.") from exc
            except requests.ConnectionError as exc:
                raise RuntimeError("Couldn't connect to the Gemini API. Check your internet connection.") from exc
            except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
                raise RuntimeError(f"Gemini returned an unusable response: {exc}") from exc

            calls = [part["functionCall"] for part in parts if "functionCall" in part]
            if not calls:
                answer = "".join(part.get("text", "") for part in parts).strip()
                if not answer:
                    answer = "Gemini returned no text response."
                self.memory.add_turn(user_text, answer)
                return answer

            # Gemini expects its function calls and their results back as a turn pair.
            contents.append({"role": "model", "parts": parts})
            function_responses = []
            for call in calls:
                name = call.get("name")
                result = self._execute_tool(name, call.get("args", {}), confirm_tool)
                function_responses.append({
                    "functionResponse": {
                        "name": name or "unknown",
                        "response": {"result": result},
                    }
                })
            contents.append({"role": "user", "parts": function_responses})

        return "I reached the maximum number of tool steps. Please split that task into smaller requests."
