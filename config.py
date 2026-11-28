import os

OLLAMA_URL = os.getenv("NOVA_OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("NOVA_MODEL", "qwen3.5:4b")
APP_NAME = "Mia"
MAX_TOOL_ROUNDS = 4
MAX_HISTORY_TURNS = 500
MAX_RECORDING_SECONDS = 90
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "nova.db")
WAKEWORD_NAME = "hey_jarvis"
WAKEWORD_ASSET_DIR = os.path.join(os.path.dirname(__file__), "data", "wakeword", "assets")
WAKEWORD_THRESHOLD = 0.5
