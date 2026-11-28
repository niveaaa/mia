"""Shared model-provider types and interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import re
from typing import Any


@dataclass
class ToolCall:
    name: str
    arguments: Any
    call_id: str = ""


@dataclass
class ProviderResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    provider_data: Any = None


class Provider(ABC):
    name: str

    @abstractmethod
    def complete(self, messages: list[dict], tools: list[dict]) -> ProviderResponse:
        """Return normalized assistant text and/or validated-later tool calls."""


def validate_model_name(name: str) -> str:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}", name):
        raise ValueError("Model name contains unsupported characters.")
    return name
