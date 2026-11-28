import threading

from PySide6.QtCore import QObject, QThread, Signal, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QLineEdit,
    QPushButton, QLabel, QMessageBox,
)
from core.agent import Agent
from voice.speech_to_text import PushToTalkWorker, SpeechToTextService


class AgentWorker(QObject):
    finished = Signal(str)
    confirmation_requested = Signal(str, object, object)

    def __init__(self, agent, prompt):
        super().__init__()
        self.agent = agent
        self.prompt = prompt

    def run(self):
        try:
            self.finished.emit(self.agent.ask(self.prompt, self.confirm_tool))
        except Exception as exc:
            self.finished.emit(f"I couldn't complete that request: {exc}")

    def confirm_tool(self, name, args):
        pending = {"event": threading.Event(), "approved": False}
        self.confirmation_requested.emit(name, args, pending)
        if not pending["event"].wait(300):
            return False
        return pending["approved"]


class NovaWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Mia Assistant")
        self.resize(580, 680)
        self.agent = Agent()
        self.voice_service = SpeechToTextService()
        self.thread = None
        self.voice_thread = None
        self.voice_worker = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        heading = QLabel("Mia  ·  Local desktop assistant")
        heading.setStyleSheet("font-size: 18px; font-weight: 600; padding: 8px;")
        layout.addWidget(heading)

        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.append(
            "Mia: Hey! I'm online when Ollama is running. Try ‘open Dolphin’ "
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

        self.status = QLabel("Ready · Text and push-to-talk")
        layout.addWidget(self.status)

    def send(self):
        prompt = self.input.text().strip()
        if not prompt or self.thread is not None:
            return
        self.input.clear()
        self.append_chat(f"You: {prompt}\n")
        self.status.setText("Thinking…")
        self.send_button.setEnabled(False)
        self.input.setEnabled(False)
        self.clear_history_button.setEnabled(False)

        self.thread = QThread()
        self.worker = AgentWorker(self.agent, prompt)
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
        self.input.setFocus()

    def cleanup_thread(self):
        self.thread.deleteLater()
        self.thread = None

    def start_voice(self):
        if self.voice_thread is not None or self.thread is not None:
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
        descriptions = {
            "open_application": f"Launch {args['application']}?",
            "set_volume": f"Set system volume to {args['percent']}%?",
            "open_website": f"Open this URL in your browser?\n\n{args['url']}",
        }
        try:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Mia needs your approval")
            dialog.setTextFormat(Qt.TextFormat.PlainText)
            dialog.setText(descriptions.get(name, "Allow this action?"))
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
