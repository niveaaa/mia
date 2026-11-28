"""Gemini generateContent API adapter."""

import requests

from config import GEMINI_API_KEY, GEMINI_MODEL
from providers.base import Provider, ProviderResponse, ToolCall, validate_model_name


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key if api_key is not None else GEMINI_API_KEY
        self.model = validate_model_name(model or GEMINI_MODEL)

    def complete(self, messages: list[dict], tools: list[dict]) -> ProviderResponse:
        if not self.api_key:
            raise RuntimeError("Gemini is selected, but GEMINI_API_KEY is not set in the environment or .env file.")

        system_parts = [{"text": m["content"]} for m in messages if m["role"] == "system"]
        contents = []
        for message in messages:
            role = message["role"]
            if role == "system":
                continue
            if role == "tool":
                contents.append({"role": "user", "parts": [{"functionResponse": {
                    "name": message.get("tool_name", "unknown"),
                    "response": {"result": message.get("content", "")},
                }}]})
            elif role == "assistant" and message.get("provider_data"):
                contents.append({"role": "model", "parts": message["provider_data"]})
            elif role == "assistant" and message.get("tool_calls"):
                parts = [{"functionCall": {
                    "name": call["function"]["name"],
                    "args": call["function"].get("arguments", {}),
                }} for call in message["tool_calls"]]
                contents.append({"role": "model", "parts": parts})
            else:
                contents.append({
                    "role": "model" if role == "assistant" else "user",
                    "parts": [{"text": message.get("content", "")}],
                })

        declarations = [{
            "name": tool["function"]["name"],
            "description": tool["function"]["description"],
            "parameters": tool["function"]["parameters"],
        } for tool in tools]
        payload = {"contents": contents, "tools": [{"functionDeclarations": declarations}]}
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}
        try:
            response = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                headers={"x-goog-api-key": self.api_key}, json=payload, timeout=(10, 120),
            )
            response.raise_for_status()
            candidate = response.json()["candidates"][0]
            parts = candidate["content"].get("parts", [])
            if not isinstance(parts, list):
                raise ValueError("Gemini returned invalid response parts.")
        except requests.Timeout as exc:
            raise RuntimeError("Gemini took too long to respond. Try again.") from exc
        except requests.ConnectionError as exc:
            raise RuntimeError("Couldn't connect to the Gemini API. Check your internet connection.") from exc
        except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
            raise RuntimeError(f"Gemini returned an unusable response: {exc}") from exc

        calls = [ToolCall(
            name=part["functionCall"].get("name", ""),
            arguments=part["functionCall"].get("args", {}),
            call_id=part["functionCall"].get("id", ""),
        ) for part in parts if "functionCall" in part]
        return ProviderResponse(
            text="".join(part.get("text", "") for part in parts).strip(),
            tool_calls=calls,
            provider_data=parts,
        )
