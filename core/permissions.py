"""Permission decisions are kept separate from model and terminal code."""

from enum import Enum
from typing import Callable


class PermissionLevel(str, Enum):
    SAFE = "safe"
    MODIFY = "modify"
    SENSITIVE = "sensitive"


class PermissionManager:
    """Auto-allow read-only tools; require a user callback for every mutation."""

    def authorize(
        self,
        tool_name: str,
        arguments: dict,
        level: PermissionLevel,
        confirm: Callable | None,
    ) -> bool:
        if level is PermissionLevel.SAFE:
            return True
        if confirm is None:
            return False
        return bool(confirm(tool_name, arguments, level))
