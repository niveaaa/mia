"""Validated, permission-aware execution for registered tools."""

import json
from typing import Callable

from pydantic import ValidationError

from core.permissions import PermissionManager
from core.tool_registry import TOOL_SPECS


class ToolExecutionEngine:
    def __init__(self, registry=None, permission_manager=None):
        self.registry = registry or TOOL_SPECS
        self.permission_manager = permission_manager or PermissionManager()

    def execute(self, name: str, raw_arguments, confirm: Callable | None = None) -> dict:
        spec = self.registry.get(name)
        if spec is None:
            return {"ok": False, "error": "Tool is not registered."}
        try:
            arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
            values = spec.arguments.model_validate(arguments).model_dump()
        except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as exc:
            return {"ok": False, "error": f"Invalid arguments for {name}: {exc}"}

        if not self.permission_manager.authorize(name, values, spec.permission, confirm):
            return {"ok": False, "error": "The user did not approve this action."}
        try:
            result = spec.function(**values)
            return result if isinstance(result, dict) else {"ok": True, "result": result}
        except Exception as exc:
            return {"ok": False, "error": f"Tool failed: {exc}"}
