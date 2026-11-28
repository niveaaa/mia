from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QSystemTrayIcon, QMenu
from interface.window import NovaWindow


class NovaTray(QSystemTrayIcon):
    def __init__(self):
        super().__init__(QIcon.fromTheme("audio-input-microphone"))
        self.setToolTip("Mia AI Assistant · microphone off")
        self.window = NovaWindow()
        self.window.wake_state_changed.connect(self.set_wake_state)
        menu = QMenu()
        open_action = QAction("Open Mia", menu)
        open_action.triggered.connect(self.show_window)
        menu.addAction(open_action)
        menu.addSeparator()
        quit_action = QAction("Quit", menu)
        quit_action.triggered.connect(self.quit_app)
        menu.addAction(quit_action)
        self.setContextMenu(menu)
        self.activated.connect(self.on_activated)

    def show_window(self):
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def set_wake_state(self, state):
        labels = {
            "starting": "Mia AI Assistant · wake-word listener starting",
            "active": "Mia AI Assistant · microphone active, listening for Hey Jarvis",
            "paused": "Mia AI Assistant · microphone paused while Mia responds",
            "off": "Mia AI Assistant · microphone off",
        }
        self.setToolTip(labels.get(state, "Mia AI Assistant · microphone off"))

    def on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window()

    def quit_app(self):
        self.hide()
        from PySide6.QtWidgets import QApplication
        QApplication.quit()
