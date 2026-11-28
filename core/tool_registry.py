from tools.applications import open_application
from tools.system import get_system_stats, set_volume
from tools.browser import open_website

TOOLS = {
    "open_application": open_application,
    "get_system_stats": get_system_stats,
    "set_volume": set_volume,
    "open_website": open_website,
}

# Side-effecting tools always require a separate user approval in the UI.
CONFIRMATION_REQUIRED = {
    "open_application": "Open application",
    "set_volume": "Change system volume",
    "open_website": "Open website",
}


def validate_tool_arguments(name, args):
    """Validate model-provided arguments before they reach a tool."""
    if name not in TOOLS:
        raise ValueError("Tool is not registered.")
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be a JSON object.")

    expected = {
        "open_application": {"application": str},
        "get_system_stats": {},
        "set_volume": {"percent": int},
        "open_website": {"url": str},
    }[name]
    if set(args) != set(expected):
        raise ValueError("Tool arguments do not match the registered tool schema.")
    for key, value_type in expected.items():
        value = args[key]
        if value_type is int:
            if type(value) is not int:
                raise ValueError(f"{key} must be an integer.")
        elif not isinstance(value, value_type):
            raise ValueError(f"{key} must be a string.")

    if name == "open_application" and args["application"] not in {
        "firefox", "dolphin", "konsole", "systemsettings", "okular", "code"
    }:
        raise ValueError("That application is not on Mia's allowlist.")
    if name == "set_volume" and not 0 <= args["percent"] <= 100:
        raise ValueError("Volume must be an integer from 0 to 100.")
    return args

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
