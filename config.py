import os

OLLAMA_URL = os.getenv("NOVA_OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("NOVA_MODEL", "qwen2.5:3b")
APP_NAME = "NOVA"
MAX_TOOL_ROUNDS = 4
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "nova.db")
