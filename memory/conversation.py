import os
import sqlite3
from config import DB_PATH


class ConversationMemory:
    def __init__(self):
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        with sqlite3.connect(DB_PATH) as db:
            db.execute("CREATE TABLE IF NOT EXISTS turns (id INTEGER PRIMARY KEY, user_text TEXT NOT NULL, assistant_text TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")

    def add_turn(self, user_text, assistant_text):
        with sqlite3.connect(DB_PATH) as db:
            db.execute("INSERT INTO turns (user_text, assistant_text) VALUES (?, ?)", (user_text, assistant_text))

    def recent_messages(self, limit=12):
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute("SELECT user_text, assistant_text FROM turns ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        messages = []
        for user_text, assistant_text in reversed(rows):
            messages.extend([
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": assistant_text},
            ])
        return messages
