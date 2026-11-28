"""Validated tools and provider-facing schemas."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Literal, Type

from pydantic import BaseModel, ConfigDict, Field

from core.permissions import PermissionLevel
from tools.applications import open_application
from tools.filesystem import (
    copy_file, create_directory, create_file, delete_file, edit_file,
    find_large_files, get_file_info, list_directory, move_file, read_file,
    rename_file, search_files,
)
from tools.system import get_system_stats, list_processes, set_volume
from tools.browser import open_website


class StrictArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class EmptyArguments(StrictArguments):
    pass


class AppArguments(StrictArguments):
    application: Literal["firefox", "dolphin", "konsole", "systemsettings", "okular", "code"]


class VolumeArguments(StrictArguments):
    percent: int = Field(ge=0, le=100)


class WebsiteArguments(StrictArguments):
    url: str


class PathArguments(StrictArguments):
    path: str


class ListDirectoryArguments(StrictArguments):
    path: str = "~/Documents"


class SearchFilesArguments(StrictArguments):
    root: str
    pattern: str


class CreateFileArguments(StrictArguments):
    path: str
    content: str = Field(max_length=16_000)


class EditFileArguments(StrictArguments):
    path: str
    old_text: str = Field(max_length=16_000)
    new_text: str = Field(max_length=16_000)


class PathPairArguments(StrictArguments):
    source: str
    destination: str


class FindLargeArguments(StrictArguments):
    root: str
    minimum_mb: int = Field(default=100, ge=1)
    limit: int = Field(default=20, ge=1, le=100)


class ProcessListArguments(StrictArguments):
    limit: int = Field(default=10, ge=1, le=50)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    arguments: Type[BaseModel]
    function: Callable
    permission: PermissionLevel

    def provider_schema(self) -> dict:
        schema = self.arguments.model_json_schema()

        def clean(value):
            if isinstance(value, dict):
                return {
                    key: clean(item) for key, item in value.items()
                    if key not in {"title", "additionalProperties", "default"}
                }
            if isinstance(value, list):
                return [clean(item) for item in value]
            return value

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": clean(schema),
            },
        }

TOOL_SPECS = {
    "list_directory": ToolSpec("list_directory", "List names and types in a permitted directory. Does not follow symlinks.", ListDirectoryArguments, list_directory, PermissionLevel.SAFE),
    "search_files": ToolSpec("search_files", "Find files by filename glob (for example '*.pdf') beneath a permitted directory.", SearchFilesArguments, search_files, PermissionLevel.SAFE),
    "read_file": ToolSpec("read_file", "Read a small UTF-8 text file inside a permitted directory.", PathArguments, read_file, PermissionLevel.SAFE),
    "get_file_info": ToolSpec("get_file_info", "Get file or directory type, size, and modification time.", PathArguments, get_file_info, PermissionLevel.SAFE),
    "find_large_files": ToolSpec("find_large_files", "Find the largest files beneath a permitted directory.", FindLargeArguments, find_large_files, PermissionLevel.SAFE),
    "create_file": ToolSpec("create_file", "Create a new UTF-8 file without overwriting an existing file.", CreateFileArguments, create_file, PermissionLevel.MODIFY),
    "edit_file": ToolSpec("edit_file", "Replace one exact text occurrence in a permitted UTF-8 file.", EditFileArguments, edit_file, PermissionLevel.MODIFY),
    "create_directory": ToolSpec("create_directory", "Create a directory inside a permitted root.", PathArguments, create_directory, PermissionLevel.MODIFY),
    "rename_file": ToolSpec("rename_file", "Rename a file within permitted roots without overwriting.", PathPairArguments, rename_file, PermissionLevel.MODIFY),
    "move_file": ToolSpec("move_file", "Move a file between permitted roots without overwriting.", PathPairArguments, move_file, PermissionLevel.MODIFY),
    "copy_file": ToolSpec("copy_file", "Copy a file between permitted roots without overwriting.", PathPairArguments, copy_file, PermissionLevel.MODIFY),
    "delete_file": ToolSpec("delete_file", "Permanently delete one file inside a permitted root.", PathArguments, delete_file, PermissionLevel.SENSITIVE),
    "open_application": ToolSpec("open_application", "Launch an installed application from the allowlist.", AppArguments, open_application, PermissionLevel.MODIFY),
    "get_system_stats": ToolSpec("get_system_stats", "Get CPU, memory, and root disk usage.", EmptyArguments, get_system_stats, PermissionLevel.SAFE),
    "list_processes": ToolSpec("list_processes", "List the top processes by RAM usage, with PID and memory size.", ProcessListArguments, list_processes, PermissionLevel.SAFE),
    "set_volume": ToolSpec("set_volume", "Set the default output volume from 0 to 100 percent.", VolumeArguments, set_volume, PermissionLevel.MODIFY),
    "open_website": ToolSpec("open_website", "Open a public HTTP(S) website in the default browser.", WebsiteArguments, open_website, PermissionLevel.MODIFY),
}

# Compatibility name for code that needs the set of registered names.
TOOLS = TOOL_SPECS
