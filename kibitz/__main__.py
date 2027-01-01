"""Start Kibitz."""
from __future__ import annotations

import signal
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine

from .controller import Controller

HERE = Path(__file__).resolve().parent


def load(controller: Controller) -> QQmlApplicationEngine:
    """Load the window with the controller as `app`."""
    view = QQmlApplicationEngine()
    view.rootContext().setContextProperty("app", controller)
    view.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    return view


def main() -> int:
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # let Ctrl+C in a terminal end the app
    gui = QGuiApplication(sys.argv)
    gui.setApplicationName("kibitz")
    gui.setApplicationDisplayName("Kibitz")
    gui.setDesktopFileName("kibitz")
    gui.setWindowIcon(QIcon(str(HERE / "assets" / "kibitz.svg")))
    controller = Controller()
    view = load(controller)
    if not view.rootObjects():
        controller.shutdown()
        return 1
    if len(sys.argv) > 1:
        controller.openFile(QUrl.fromLocalFile(str(Path(sys.argv[1]).resolve())))
    code = gui.exec()
    controller.shutdown()
    del view
    return code


if __name__ == "__main__":
    sys.exit(main())
