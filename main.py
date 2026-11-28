import sys
from PySide6.QtWidgets import QApplication
from interface.tray import NovaTray


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("NOVA")
    app.setQuitOnLastWindowClosed(False)
    tray = NovaTray()
    tray.show_window()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
