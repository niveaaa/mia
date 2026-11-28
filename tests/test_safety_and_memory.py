import tempfile
import queue
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from core.agent import Agent
from core.tool_registry import validate_tool_arguments
from memory import conversation
from tools.browser import open_website
from voice.wake_word import WakeWordWorker, _download_asset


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


class WakeWordCaptureTests(unittest.TestCase):
    @patch("voice.wake_word.requests.get")
    def test_feature_asset_download_is_atomic_and_skips_existing_file(self, get_mock):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "feature.onnx"
            response = SimpleNamespace(
                raise_for_status=lambda: None,
                iter_content=lambda chunk_size: [b"model-data"],
                __enter__=lambda self: self,
                __exit__=lambda self, *args: None,
            )
            get_mock.return_value.__enter__.return_value = response
            _download_asset("https://models.example/feature.onnx", str(path))
            self.assertEqual(path.read_bytes(), b"model-data")
            _download_asset("https://models.example/feature.onnx", str(path))
            get_mock.assert_called_once()

    def test_command_capture_stops_after_silence(self):
        worker = WakeWordWorker(SimpleNamespace(), stop_event=threading.Event())
        worker._audio_queue = queue.Queue(maxsize=50)
        for _ in range(6):
            worker._audio_queue.put(np.full(1280, 6000, dtype=np.int16))
        for _ in range(35):
            worker._audio_queue.put(np.zeros(1280, dtype=np.int16))
        captured = worker._record_command()
        self.assertGreaterEqual(len(captured), 6)
        self.assertLess(len(captured), 41)

    def test_silence_without_speech_is_ignored(self):
        worker = WakeWordWorker(SimpleNamespace())
        worker._audio_queue = queue.Queue(maxsize=200)
        for _ in range(150):
            worker._audio_queue.put(np.zeros(1280, dtype=np.int16))
        self.assertEqual(worker._record_command(), [])


if __name__ == "__main__":
    unittest.main()
