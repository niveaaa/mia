"""OpenAI Responses API adapter."""

import json

import requests

from config import OPENAI_API_KEY, OPENAI_MODEL
from providers.base import Provider, ProviderResponse, ToolCall, validate_model_name


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key if api_key is not None else OPENAI_API_KEY
        self.model = validate_model_name(model or OPENAI_MODEL)

    def complete(self, messages: list[dict], tools: list[dict]) -> ProviderResponse:
        if not self.api_key:
            raise RuntimeError("OpenAI is selected, but OPENAI_API_KEY is not set in the environment or .env file.")

        inputs = []
        for message in messages:
            if message["role"] == "tool":
                inputs.append({
                    "type": "function_call_output",
                    "call_id": message.get("tool_call_id", ""),
                    "output": message.get("content", ""),
                })
            elif message["role"] == "assistant" and message.get("provider_data"):
                inputs.extend(message["provider_data"])
            else:
                inputs.append({"role": message["role"], "content": message.get("content", "")})

        function_tools = [{
            "type": "function",
            "name": item["function"]["name"],
            "description": item["function"]["description"],
            "parameters": item["function"]["parameters"],
            "strict": False,
        } for item in tools]
        try:
            response = requests.post(
                "https://api.openai.com/v1/responses",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "input": inputs, "tools": function_tools},
                timeout=(10, 120),
            )
            response.raise_for_status()
            output = response.json()["output"]
            if not isinstance(output, list):
                raise ValueError("OpenAI returned invalid output items.")
        except requests.Timeout as exc:
            raise RuntimeError("OpenAI took too long to respond. Try again.") from exc
        except requests.ConnectionError as exc:
            raise RuntimeError("Couldn't connect to the OpenAI API. Check your internet connection.") from exc
        except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
            raise RuntimeError(f"OpenAI returned an unusable response: {exc}") from exc

        calls = []
        text_parts = []
        for item in output:
            if item.get("type") == "function_call":
                arguments = item.get("arguments", "{}")
                try:
                    arguments = json.loads(arguments) if isinstance(arguments, str) else arguments
                except json.JSONDecodeError:
                    pass
                calls.append(ToolCall(
                    name=item.get("name", ""),
                    arguments=arguments,
                    call_id=item.get("call_id", ""),
                ))
            elif item.get("type") == "message":
                text_parts.extend(
                    part.get("text", "") for part in item.get("content", [])
                    if part.get("type") == "output_text"
                )
        return ProviderResponse(
            text="".join(text_parts).strip(),
            tool_calls=calls,
            provider_data=output,
        )
