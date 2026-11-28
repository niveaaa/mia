import os
from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL = os.getenv("NOVA_OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("NOVA_MODEL", "qwen3.5:4b")
LLM_PROVIDER = os.getenv("NOVA_LLM_PROVIDER", "ollama").lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
APP_NAME = "Mia"
MAX_TOOL_ROUNDS = 4
MAX_HISTORY_TURNS = 500
MAX_RECORDING_SECONDS = 90
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "nova.db")
WAKEWORD_NAME = "hey_jarvis"
WAKEWORD_ASSET_DIR = os.path.join(os.path.dirname(__file__), "data", "wakeword", "assets")
WAKEWORD_THRESHOLD = 0.5
