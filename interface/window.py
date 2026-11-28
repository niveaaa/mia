import threading

from PySide6.QtCore import QObject, QThread, Signal, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QLineEdit,
    QPushButton, QLabel, QMessageBox, QComboBox,
)
from PySide6.QtCore import QSettings
from config import LLM_PROVIDER
from core.agent import Agent
from voice.speech_to_text import PushToTalkWorker, SpeechToTextService
from voice.wake_word import WakeWordWorker


def confirmation_text(name, args):
    """Build a confirmation prompt without assuming every tool's arguments exist."""
    if not isinstance(args, dict):
        args = {}
    if name == "open_application" and isinstance(args.get("application"), str):
        return f"Launch {args['application']}?"
    if name == "set_volume" and type(args.get("percent")) is int:
        return f"Set system volume to {args['percent']}%?"
    if name == "open_website" and isinstance(args.get("url"), str):
        return f"Open this URL in your browser?\n\n{args['url']}"
    return "Allow this action?"


class AgentWorker(QObject):
    finished = Signal(str)
    confirmation_requested = Signal(str, object, object)

    def __init__(self, agent, prompt, provider):
        super().__init__()
        self.agent = agent
        self.prompt = prompt
        self.provider = provider

    def run(self):
        try:
            self.finished.emit(self.agent.ask(self.prompt, self.confirm_tool, self.provider))
        except Exception as exc:
            self.finished.emit(f"I couldn't complete that request: {exc}")

    def confirm_tool(self, name, args):
        pending = {"event": threading.Event(), "approved": False}
        self.confirmation_requested.emit(name, args, pending)
        if not pending["event"].wait(300):
            return False
        return pending["approved"]


class NovaWindow(QWidget):
    wake_state_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Mia Assistant")
        self.resize(580, 680)
        self.agent = Agent()
        self.settings = QSettings("NOVA", "Mia")
        self.voice_service = SpeechToTextService()
        self.thread = None
        self.voice_thread = None
        self.voice_worker = None
        self.wake_thread = None
        self.wake_worker = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        heading = QLabel("Mia  ·  Local desktop assistant")
        heading.setStyleSheet("font-size: 18px; font-weight: 600; padding: 8px;")
        layout.addWidget(heading)

        provider_row = QHBoxLayout()
        provider_row.addWidget(QLabel("Model provider"))
        self.provider_selector = QComboBox()
        self.provider_selector.addItem("Qwen · local Ollama", "ollama")
        self.provider_selector.addItem("Gemini · Google API", "gemini")
        saved_provider = self.settings.value("llm_provider", LLM_PROVIDER, type=str)
        provider_index = self.provider_selector.findData(saved_provider)
        self.provider_selector.setCurrentIndex(provider_index if provider_index >= 0 else 0)
        self.provider_selector.currentIndexChanged.connect(self.save_provider)
        provider_row.addWidget(self.provider_selector)
        layout.addLayout(provider_row)

        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.append(
            "Mia: Hey! Choose Qwen or Gemini above, then try ‘open Dolphin’ "
            "or ‘check my RAM usage’. You can also hold the voice button to speak.\n"
        )
        layout.addWidget(self.chat)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask Mia to do something…")
        self.input.returnPressed.connect(self.send)
        row.addWidget(self.input)
        self.send_button = QPushButton("Send")
        self.send_button.clicked.connect(self.send)
        row.addWidget(self.send_button)
        layout.addLayout(row)

        self.clear_history_button = QPushButton("Clear saved history…")
        self.clear_history_button.clicked.connect(self.clear_history)
        layout.addWidget(self.clear_history_button)

        voice_row = QHBoxLayout()
        self.voice_button = QPushButton("🎙  Hold to talk")
        self.voice_button.setToolTip("Press and hold while speaking, then release to transcribe.")
        self.voice_button.pressed.connect(self.start_voice)
        self.voice_button.released.connect(self.stop_voice)
        self.voice_button.setMinimumHeight(42)
        voice_row.addWidget(self.voice_button)
        layout.addLayout(voice_row)

        self.wake_word_button = QPushButton("Start hands-free listening")
        self.wake_word_button.setToolTip(
            "Opt in to continuous local microphone listening for ‘Hey Jarvis’."
        )
        self.wake_word_button.clicked.connect(self.toggle_wake_word)
        layout.addWidget(self.wake_word_button)

        self.status = QLabel("Ready · microphone off")
        layout.addWidget(self.status)

    def send(self):
        prompt = self.input.text().strip()
        if not prompt or self.thread is not None:
            return
        if self.wake_worker is not None:
            self.wake_worker.pause_listening()
        self.input.clear()
        self.append_chat(f"You: {prompt}\n")
        self.status.setText("Thinking…")
        self.send_button.setEnabled(False)
        self.input.setEnabled(False)
        self.clear_history_button.setEnabled(False)
        self.provider_selector.setEnabled(False)

        self.thread = QThread()
        self.worker = AgentWorker(self.agent, prompt, self.provider_selector.currentData())
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.on_reply)
        self.worker.confirmation_requested.connect(self.confirm_tool)
        self.worker.finished.connect(self.thread.quit)
        self.thread.finished.connect(self.cleanup_thread)
        self.thread.start()

    def on_reply(self, reply):
        self.append_chat(f"Mia: {reply}\n")
        self.status.setText("Ready")
        self.send_button.setEnabled(True)
        self.input.setEnabled(True)
        self.clear_history_button.setEnabled(True)
        self.provider_selector.setEnabled(True)
        if self.wake_worker is not None:
            self.wake_worker.resume_listening()
            self.status.setText("Wake-word listening active · microphone on · say ‘Hey Jarvis’.")
        self.input.setFocus()

    def cleanup_thread(self):
        self.thread.deleteLater()
        self.thread = None
        # Ensure the hands-free listener is unpaused after the agent thread exits,
        # including when the reply is a follow-up question.
        if self.wake_worker is not None:
            self.wake_worker.resume_listening()
            self.status.setText("Wake-word listening active · microphone on · say ‘Hey Jarvis’.")

    def save_provider(self, index):
        self.settings.setValue("llm_provider", self.provider_selector.itemData(index))

    def start_voice(self):
        if self.voice_thread is not None or self.thread is not None or self.wake_thread is not None:
            return
        self.voice_button.setText("🎙  Listening… release to finish")
        self.voice_button.setEnabled(True)
        self.status.setText("Starting microphone and loading speech model…")

        self.voice_thread = QThread()
        self.voice_worker = PushToTalkWorker(self.voice_service)
        self.voice_worker.moveToThread(self.voice_thread)
        self.voice_thread.started.connect(self.voice_worker.run)
        self.voice_worker.status.connect(self.status.setText)
        self.voice_worker.transcript.connect(self.on_voice_transcript)
        self.voice_worker.error.connect(self.on_voice_error)
        self.voice_worker.finished.connect(self.voice_thread.quit)
        self.voice_thread.finished.connect(self.cleanup_voice_thread)
        self.voice_thread.start()

    def stop_voice(self):
        if self.voice_worker is not None:
            self.voice_worker.stop_recording()
            self.voice_button.setText("Processing speech…")
            self.voice_button.setEnabled(False)

    def toggle_wake_word(self):
        if self.wake_thread is not None:
            self.wake_word_button.setText("Stopping wake-word listener…")
            self.wake_word_button.setEnabled(False)
            self.wake_worker.stop()
            return
        if self.voice_thread is not None or self.thread is not None:
            self.status.setText("Finish the current voice or chat request before enabling wake-word listening.")
            return
        self.wake_word_button.setText("Stop hands-free listening")
        self.voice_button.setEnabled(False)
        self.status.setText("Starting local wake-word listener…")
        self.wake_thread = QThread()
        self.wake_worker = WakeWordWorker(self.voice_service)
        self.wake_worker.moveToThread(self.wake_thread)
        self.wake_thread.started.connect(self.wake_worker.run)
        self.wake_worker.status.connect(self.status.setText)
        self.wake_worker.microphone_state.connect(self.on_wake_microphone_state)
        self.wake_worker.transcript.connect(self.on_wake_transcript)
        self.wake_worker.error.connect(self.on_wake_error)
        self.wake_worker.finished.connect(self.wake_thread.quit)
        self.wake_thread.finished.connect(self.cleanup_wake_thread)
        self.wake_thread.start()
        self.wake_state_changed.emit("starting")

    def on_wake_transcript(self, text):
        self.append_chat(f"You (wake word): {text}\n")
        self.input.setText(text)
        self.send()

    def on_wake_error(self, message):
        self.status.setText("Wake-word listening needs attention")
        self.append_chat(f"Mia (wake word): {message}\n")

    def on_wake_microphone_state(self, state):
        self.wake_state_changed.emit(state)

    def cleanup_wake_thread(self):
        if self.wake_thread is not None:
            self.wake_thread.deleteLater()
        self.wake_thread = None
        self.wake_worker = None
        self.wake_word_button.setEnabled(True)
        self.wake_word_button.setText("Start hands-free listening")
        self.voice_button.setEnabled(True)
        if self.thread is None:
            self.status.setText("Ready · microphone off")

    def on_voice_transcript(self, text):
        self.append_chat(f"You (voice): {text}\n")
        self.input.setText(text)
        self.status.setText("Voice recognised · sending to Mia…")
        self.send()

    def on_voice_error(self, message):
        self.status.setText("Voice input needs attention")
        self.append_chat(f"Mia (voice): {message}\n")

    def append_chat(self, text):
        cursor = self.chat.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.chat.setTextCursor(cursor)
        self.chat.insertPlainText(text)
        self.chat.ensureCursorVisible()

    def confirm_tool(self, name, args, pending):
        try:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Mia needs your approval")
            dialog.setTextFormat(Qt.TextFormat.PlainText)
            dialog.setText(confirmation_text(name, args))
            dialog.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            dialog.setDefaultButton(QMessageBox.StandardButton.No)
            pending["approved"] = dialog.exec() == QMessageBox.StandardButton.Yes
        finally:
            pending["event"].set()

    def clear_history(self):
        choice = QMessageBox.question(
            self,
            "Clear saved conversation history?",
            "This permanently deletes Mia's saved conversation history from this device.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if choice == QMessageBox.StandardButton.Yes:
            self.agent.memory.clear()
            self.chat.clear()
            self.append_chat("Mia: Saved conversation history cleared.\n")
            self.status.setText("History cleared")

    def cleanup_voice_thread(self):
        if self.voice_thread is not None:
            self.voice_thread.deleteLater()
        self.voice_thread = None
        self.voice_worker = None
        self.voice_button.setEnabled(True)
        self.voice_button.setText("🎙  Hold to talk")
        if self.thread is None:
            self.status.setText("Ready")
