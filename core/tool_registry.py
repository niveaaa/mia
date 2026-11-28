from tools.applications import open_application
from tools.system import get_system_stats, set_volume
from tools.browser import open_website

TOOLS = {
    "open_application": open_application,
    "get_system_stats": get_system_stats,
    "set_volume": set_volume,
    "open_website": open_website,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "open_application",
            "description": "Open an installed desktop application from the approved application list.",
            "parameters": {"type": "object", "properties": {
                "application": {"type": "string", "enum": ["firefox", "dolphin", "konsole", "systemsettings", "okular", "code"]}
            }, "required": ["application"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_system_stats",
            "description": "Get current CPU, memory and disk usage. Use this to answer system performance questions.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "set_volume",
            "description": "Set the default audio output volume to a percentage between 0 and 100.",
            "parameters": {"type": "object", "properties": {
                "percent": {"type": "integer", "minimum": 0, "maximum": 100}
            }, "required": ["percent"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "open_website",
            "description": "Open a website in the default browser. Only use an http or https URL.",
            "parameters": {"type": "object", "properties": {
                "url": {"type": "string", "description": "A complete http or https URL"}
            }, "required": ["url"]}
        }
    },
]
