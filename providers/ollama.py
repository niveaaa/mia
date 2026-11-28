"""Ollama chat API adapter."""

import json

import requests

from config import MODEL, OLLAMA_URL
from providers.base import Provider, ProviderResponse, ToolCall, validate_model_name


class OllamaProvider(Provider):
    name = "ollama"

    def __init__(self, model: str | None = None, base_url: str | None = None):
        self.model = validate_model_name(model or MODEL)
        self.base_url = (base_url or OLLAMA_URL).rstrip("/")

    def complete(self, messages: list[dict], tools: list[dict]) -> ProviderResponse:
        payload_messages = []
        for message in messages:
            item = {key: value for key, value in message.items() if key in {
                "role", "content", "tool_calls", "tool_name", "tool_call_id",
            }}
            payload_messages.append(item)
        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={"model": self.model, "messages": payload_messages, "tools": tools, "stream": False},
                timeout=(10, 120),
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

        calls = []
        for call in message.get("tool_calls", []) or []:
            function = call.get("function", {})
            arguments = function.get("arguments", {})
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    pass
            calls.append(ToolCall(
                name=function.get("name", ""),
                arguments=arguments,
                call_id=call.get("id", ""),
            ))
        return ProviderResponse(
            text=message.get("content", "") or "",
            tool_calls=calls,
            provider_data=message,
        )
