import os
import sqlite3
from contextlib import contextmanager
from config import DB_PATH, MAX_HISTORY_TURNS


@contextmanager
def _connection():
    db = sqlite3.connect(DB_PATH)
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


class ConversationMemory:
    def __init__(self):
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        with _connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS turns (id INTEGER PRIMARY KEY, user_text TEXT NOT NULL, assistant_text TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
            db.execute("CREATE TABLE IF NOT EXISTS tool_events (id INTEGER PRIMARY KEY, tool_name TEXT NOT NULL, ok INTEGER NOT NULL, summary TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")

    def add_turn(self, user_text, assistant_text):
        with _connection() as db:
            db.execute("INSERT INTO turns (user_text, assistant_text) VALUES (?, ?)", (user_text, assistant_text))
            db.execute(
                "DELETE FROM turns WHERE id NOT IN (SELECT id FROM turns ORDER BY id DESC LIMIT ?)",
                (MAX_HISTORY_TURNS,),
            )

    def recent_messages(self, limit=12):
        with _connection() as db:
            rows = db.execute("SELECT user_text, assistant_text FROM turns ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        messages = []
        for user_text, assistant_text in reversed(rows):
            messages.extend([
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": assistant_text},
            ])
        return messages

    def history(self, limit=20):
        with _connection() as db:
            return db.execute(
                "SELECT user_text, assistant_text, created_at FROM turns ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()[::-1]

    def record_tool_event(self, tool_name, arguments, result):
        # Keep an audit trail without saving file contents or full tool outputs.
        if result.get("ok"):
            summary = next((str(result[key]) for key in ("message", "path", "destination") if key in result), "completed")
            ok = 1
        else:
            summary = str(result.get("error", "failed"))
            ok = 0
        summary = summary[:500]
        with _connection() as db:
            db.execute(
                "INSERT INTO tool_events (tool_name, ok, summary) VALUES (?, ?, ?)",
                (tool_name, ok, summary),
            )
            db.execute(
                "DELETE FROM tool_events WHERE id NOT IN (SELECT id FROM tool_events ORDER BY id DESC LIMIT ?)",
                (MAX_HISTORY_TURNS,),
            )

    def recent_tool_events(self, limit=20):
        with _connection() as db:
            return db.execute(
                "SELECT tool_name, ok, summary, created_at FROM tool_events ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()[::-1]

    def clear(self):
        with _connection() as db:
            db.execute("DELETE FROM turns")
            db.execute("DELETE FROM tool_events")
