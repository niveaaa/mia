import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core.agent import Agent
from core.execution_engine import ToolExecutionEngine
from core.permissions import PermissionLevel, PermissionManager
from core.tool_registry import TOOL_SPECS
from memory import conversation
from providers.base import ProviderResponse, ToolCall
from providers.gemini import GeminiProvider
from providers.ollama import OllamaProvider
from providers.openai import OpenAIProvider
from tools import filesystem
from tools.browser import open_website


class FakeMemory:
    def __init__(self):
        self.turns = []
        self.events = []

    def recent_messages(self, limit=12):
        return []

    def add_turn(self, user_text, assistant_text):
        self.turns.append((user_text, assistant_text))

    def record_tool_event(self, name, arguments, result):
        self.events.append((name, result))


class FakeProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def complete(self, messages, tools):
        self.requests.append((messages, tools))
        return self.responses.pop(0)


class ToolRegistryTests(unittest.TestCase):
    def test_tool_arguments_reject_extra_fields_and_bool_as_integer(self):
        engine = ToolExecutionEngine()
        self.assertFalse(engine.execute("set_volume", {"percent": True}, confirm=lambda *_: True)["ok"])
        self.assertFalse(engine.execute("set_volume", {"percent": 20, "command": "id"}, confirm=lambda *_: True)["ok"])

    def test_application_schema_is_allowlisted(self):
        result = ToolExecutionEngine().execute(
            "open_application", {"application": "sh"}, confirm=lambda *_: True,
        )
        self.assertFalse(result["ok"])

    def test_provider_schema_uses_tool_name_and_json_schema(self):
        schema = TOOL_SPECS["set_volume"].provider_schema()
        self.assertEqual(schema["function"]["name"], "set_volume")
        self.assertIn("percent", schema["function"]["parameters"]["properties"])

    def test_mutation_is_denied_without_confirmation_callback(self):
        result = ToolExecutionEngine().execute("create_directory", {"path": "~/Documents/mia-test"})
        self.assertFalse(result["ok"])
        self.assertEqual(PermissionManager().authorize("delete_file", {}, PermissionLevel.SENSITIVE, None), False)


class FilesystemSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name).resolve()
        self.roots_patch = patch("tools.filesystem.ALLOWED_FILESYSTEM_ROOTS", [str(self.root)])
        self.roots_patch.start()

    def tearDown(self):
        self.roots_patch.stop()
        self.temp_dir.cleanup()

    def test_rejects_traversal_outside_allowed_root(self):
        with self.assertRaises(ValueError):
            filesystem.resolve_user_path(str(self.root / ".." / "outside"))

    def test_rejects_symlink_escape(self):
        outside = self.root.parent / (self.root.name + "-outside")
        outside.mkdir()
        link = self.root / "escape"
        try:
            link.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                filesystem.resolve_user_path(str(link / "secret.txt"))
        finally:
            link.unlink(missing_ok=True)
            outside.rmdir()

    def test_create_does_not_overwrite_and_edit_requires_unique_match(self):
        target = self.root / "notes.txt"
        self.assertTrue(filesystem.create_file(str(target), "one two") ["ok"])
        self.assertFalse(filesystem.create_file(str(target), "replace") ["ok"])
        self.assertFalse(filesystem.edit_file(str(target), "missing", "x")["ok"])
        self.assertTrue(filesystem.edit_file(str(target), "one", "three")["ok"])
        self.assertEqual(target.read_text(), "three two")

    def test_directory_deletion_is_not_supported(self):
        directory = self.root / "folder"
        directory.mkdir()
        result = filesystem.delete_file(str(directory))
        self.assertFalse(result["ok"])
        self.assertTrue(directory.exists())

    def test_file_read_is_limited_to_configured_root(self):
        file_path = self.root / "sample.txt"
        file_path.write_text("hello")
        result = filesystem.read_file(str(file_path))
        self.assertEqual(result["content"], "hello")

    def test_copy_is_limited_and_never_overwrites(self):
        source = self.root / "source.txt"
        destination = self.root / "destination.txt"
        source.write_text("source")
        destination.write_text("keep")
        with self.assertRaises(ValueError):
            filesystem.copy_file(str(source), str(destination))
        self.assertEqual(destination.read_text(), "keep")
        destination.unlink()
        self.assertTrue(filesystem.copy_file(str(source), str(destination))["ok"])
        self.assertEqual(destination.read_text(), "source")

    def test_move_into_symlink_cannot_escape_root(self):
        outside = self.root.parent / (self.root.name + "-outside")
        outside.mkdir()
        source = self.root / "source.txt"
        source.write_text("source")
        link = self.root / "linked-directory"
        try:
            link.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                filesystem.move_file(str(source), str(link / "moved.txt"))
            self.assertTrue(source.exists())
            self.assertFalse((outside / "moved.txt").exists())
        finally:
            link.unlink(missing_ok=True)
            outside.rmdir()


class PermissionAndAgentTests(unittest.TestCase):
    def test_agent_runs_tool_only_after_confirmation_and_uses_result(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            target = root / "created.txt"
            fake_memory = FakeMemory()
            fake_provider = FakeProvider([
                ProviderResponse(tool_calls=[ToolCall("create_file", {"path": str(target), "content": "hello"}, "call-1")]),
                ProviderResponse(text="The file was created."),
            ])
            with patch("tools.filesystem.ALLOWED_FILESYSTEM_ROOTS", [str(root)]):
                agent = Agent(memory=fake_memory, provider_factory=lambda *_: fake_provider)
                result = agent.ask(
                    "Create a file", confirm_tool=lambda name, args, level: name == "create_file",
                    provider="ollama",
                )
            self.assertEqual(result, "The file was created.")
            self.assertEqual(target.read_text(), "hello")
            self.assertEqual(len(fake_memory.events), 1)
            self.assertIn('"ok": true', fake_provider.requests[1][0][-1]["content"])

    def test_rejected_mutation_does_not_run(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "not-created.txt"
            result = ToolExecutionEngine().execute(
                "create_file", {"path": str(target), "content": "x"}, confirm=lambda *_: False,
            )
            self.assertFalse(result["ok"])
            self.assertFalse(target.exists())


class ProviderNormalizationTests(unittest.TestCase):
    @staticmethod
    def fake_response(payload):
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: payload,
        )

    @patch("providers.ollama.requests.post")
    def test_ollama_tool_call_normalizes(self, post):
        post.return_value = self.fake_response({"message": {"content": "", "tool_calls": [{
            "id": "call-1", "function": {"name": "get_system_stats", "arguments": {}}
        }]}})
        result = OllamaProvider().complete([{"role": "user", "content": "stats"}], [])
        self.assertEqual(result.tool_calls[0].name, "get_system_stats")

    @patch("providers.gemini.requests.post")
    def test_gemini_function_call_normalizes_and_keeps_parts(self, post):
        parts = [{"functionCall": {"name": "get_system_stats", "args": {}}}]
        post.return_value = self.fake_response({"candidates": [{"content": {"parts": parts}}]})
        result = GeminiProvider(api_key="dummy-key").complete([{"role": "user", "content": "stats"}], [])
        self.assertEqual(result.tool_calls[0].name, "get_system_stats")
        self.assertEqual(result.provider_data, parts)

    @patch("providers.openai.requests.post")
    def test_openai_function_call_normalizes(self, post):
        post.return_value = self.fake_response({"output": [{
            "type": "function_call", "name": "get_system_stats", "arguments": "{}", "call_id": "call-1"
        }]})
        result = OpenAIProvider(api_key="dummy-key").complete([{"role": "user", "content": "stats"}], [])
        self.assertEqual(result.tool_calls[0].arguments, {})

    def test_cloud_provider_requires_key_without_network_request(self):
        with self.assertRaises(RuntimeError):
            GeminiProvider(api_key="").complete([{"role": "user", "content": "hi"}], [])


class BrowserSafetyTests(unittest.TestCase):
    def test_rejects_local_and_credential_urls(self):
        for url in ("http://127.0.0.1/admin", "http://printer.local/", "https://user:password@example.com/"):
            with self.subTest(url=url):
                self.assertFalse(open_website(url)["ok"])

    @patch("tools.browser.webbrowser.open", return_value=True)
    @patch("tools.browser.socket.getaddrinfo")
    def test_opens_public_http_url(self, getaddrinfo, open_mock):
        getaddrinfo.return_value = [(None, None, None, None, ("93.184.216.34", 443))]
        result = open_website("https://example.com")
        self.assertTrue(result["ok"])
        open_mock.assert_called_once_with("https://example.com")

    @patch("tools.browser.webbrowser.open")
    @patch("tools.browser.socket.getaddrinfo")
    def test_rejects_domain_resolving_to_private_ip(self, getaddrinfo, open_mock):
        getaddrinfo.return_value = [(None, None, None, None, ("192.168.1.5", 443))]
        result = open_website("https://internal.example")
        self.assertFalse(result["ok"])
        open_mock.assert_not_called()


class ConversationRetentionTests(unittest.TestCase):
    def test_retention_clear_and_redacted_tool_log(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(conversation, "DB_PATH", str(Path(temp_dir) / "history.db")), \
                 patch.object(conversation, "MAX_HISTORY_TURNS", 2):
                memory = conversation.ConversationMemory()
                for index in range(3):
                    memory.add_turn(f"user {index}", f"assistant {index}")
                self.assertEqual(len(memory.recent_messages(limit=12)), 4)
                self.assertEqual(memory.history(2)[0][0], "user 1")
                memory.record_tool_event("read_file", {"path": "/safe/a"}, {"ok": True, "content": "private", "path": "/safe/a"})
                self.assertNotIn("private", str(memory.recent_tool_events()))
                memory.clear()
                self.assertEqual(memory.recent_messages(), [])
                self.assertEqual(memory.recent_tool_events(), [])


if __name__ == "__main__":
    unittest.main()
