import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core.agent import Agent
from core.tool_registry import validate_tool_arguments
from memory import conversation
from tools.browser import open_website


class ToolValidationTests(unittest.TestCase):
    def test_valid_tool_arguments(self):
        self.assertEqual(
            validate_tool_arguments("set_volume", {"percent": 35}),
            {"percent": 35},
        )

    def test_rejects_bool_as_volume_integer(self):
        with self.assertRaises(ValueError):
            validate_tool_arguments("set_volume", {"percent": True})

    def test_rejects_extra_arguments(self):
        with self.assertRaises(ValueError):
            validate_tool_arguments("get_system_stats", {"command": "id"})

    def test_rejects_local_and_credential_urls(self):
        for url in (
            "http://127.0.0.1/admin",
            "http://printer.local/",
            "https://user:password@example.com/",
        ):
            with self.subTest(url=url):
                self.assertFalse(open_website(url)["ok"])

    @patch("tools.browser.webbrowser.open", return_value=True)
    def test_opens_public_http_url(self, open_mock):
        result = open_website("https://example.com")
        self.assertTrue(result["ok"])
        open_mock.assert_called_once_with("https://example.com")

    def test_side_effect_is_denied_without_confirmation_callback(self):
        model_replies = [
            {"message": {"tool_calls": [{"function": {
                "name": "set_volume", "arguments": {"percent": 40},
            }}]}},
            {"message": {"content": "I left the volume unchanged."}},
        ]
        fake_memory = SimpleNamespace(recent_messages=lambda: [], add_turn=lambda *_: None)
        response = lambda payload: SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: payload,
        )
        with patch("core.agent.ConversationMemory", return_value=fake_memory), \
             patch("core.agent.requests.post", side_effect=[response(x) for x in model_replies]), \
             patch("core.agent.TOOLS") as tools:
            answer = Agent().ask("Set volume to 40")
        self.assertEqual(answer, "I left the volume unchanged.")
        tools["set_volume"].assert_not_called()


class ConversationRetentionTests(unittest.TestCase):
    def test_retention_and_clear(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(conversation, "DB_PATH", str(Path(temp_dir) / "history.db")), \
                 patch.object(conversation, "MAX_HISTORY_TURNS", 2):
                memory = conversation.ConversationMemory()
                for index in range(3):
                    memory.add_turn(f"user {index}", f"assistant {index}")
                messages = memory.recent_messages(limit=12)
                self.assertEqual(len(messages), 4)
                self.assertEqual(messages[0]["content"], "user 1")
                memory.clear()
                self.assertEqual(memory.recent_messages(), [])


if __name__ == "__main__":
    unittest.main()
