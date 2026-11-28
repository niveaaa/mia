import os
import tomllib
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = ROOT_DIR / "config.toml"
load_dotenv(ROOT_DIR / ".env")

try:
    with CONFIG_PATH.open("rb") as config_file:
        _FILE_CONFIG = tomllib.load(config_file)
except FileNotFoundError:
    _FILE_CONFIG = {}

_LLM_CONFIG = _FILE_CONFIG.get("llm", {})
_SECURITY_CONFIG = _FILE_CONFIG.get("security", {})
_AGENT_CONFIG = _FILE_CONFIG.get("agent", {})

OLLAMA_URL = os.getenv("NOVA_OLLAMA_URL", _LLM_CONFIG.get("ollama_url", "http://localhost:11434"))
MODEL = os.getenv("NOVA_MODEL", _LLM_CONFIG.get("ollama_model", "qwen3.5:4b"))
LLM_PROVIDER = os.getenv("NOVA_LLM_PROVIDER", _LLM_CONFIG.get("provider", "ollama")).lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", _LLM_CONFIG.get("gemini_model", "gemini-3.8-flash"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", _LLM_CONFIG.get("openai_model", "gpt-6.2-sol"))
ALLOWED_FILESYSTEM_ROOTS = _SECURITY_CONFIG.get(
    "allowed_filesystem_roots",
    ["~/Documents", "~/Documents/Projects", "~/Downloads", "~/Desktop", "~/Projects"],
)
MAX_FILE_BYTES = int(_SECURITY_CONFIG.get("max_file_bytes", 1_048_576))
MAX_COPY_BYTES = int(_SECURITY_CONFIG.get("max_copy_bytes", 1_073_741_824))
HISTORY_CONTEXT_TURNS = int(_AGENT_CONFIG.get("history_context_turns", 6))
CLOUD_INCLUDE_HISTORY = bool(_LLM_CONFIG.get("include_history_for_cloud", False))
APP_NAME = "Mia"
MAX_TOOL_ROUNDS = int(_AGENT_CONFIG.get("max_tool_rounds", 6))
MAX_HISTORY_TURNS = int(_AGENT_CONFIG.get("max_history_turns", 500))
MAX_RECORDING_SECONDS = 90
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "nova.db")
WAKEWORD_NAME = "hey_jarvis"
WAKEWORD_ASSET_DIR = os.path.join(os.path.dirname(__file__), "data", "wakeword", "assets")
WAKEWORD_THRESHOLD = 0.5
