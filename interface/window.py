from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QLineEdit, QPushButton, QLabel
from core.agent import Agent


class Worker(QObject):
    finished = Signal(str)

    def __init__(self, agent, prompt):
        super().__init__()
        self.agent = agent
        self.prompt = prompt

    def run(self):
        try:
            self.finished.emit(self.agent.ask(self.prompt))
        except Exception as exc:
            self.finished.emit(f"I couldn't reach the local AI service: {exc}")


class NovaWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NOVA Assistant")
        self.resize(560, 640)
        self.agent = Agent()
        self.thread = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        heading = QLabel("NOVA  ·  Local desktop assistant")
        heading.setStyleSheet("font-size: 18px; font-weight: 600; padding: 8px;")
        layout.addWidget(heading)
        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.append("NOVA: Hey! I'm online when Ollama is running. Try ‘open Dolphin’ or ‘check my RAM usage’.\n")
        layout.addWidget(self.chat)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask NOVA to do something…")
        self.input.returnPressed.connect(self.send)
        row.addWidget(self.input)
        self.send_button = QPushButton("Send")
        self.send_button.clicked.connect(self.send)
        row.addWidget(self.send_button)
        layout.addLayout(row)
        self.status = QLabel("Text mode · Voice input is the next milestone")
        layout.addWidget(self.status)

    def send(self):
        prompt = self.input.text().strip()
        if not prompt or self.thread is not None:
            return
        self.input.clear()
        self.chat.append(f"You: {prompt}")
        self.status.setText("Thinking…")
        self.send_button.setEnabled(False)
        self.thread = QThread()
        self.worker = Worker(self.agent, prompt)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.on_reply)
        self.worker.finished.connect(self.thread.quit)
        self.thread.finished.connect(self.cleanup_thread)
        self.thread.start()

    def on_reply(self, reply):
        self.chat.append(f"NOVA: {reply}\n")
        self.status.setText("Ready")
        self.send_button.setEnabled(True)

    def cleanup_thread(self):
        self.thread.deleteLater()
        self.thread = None
