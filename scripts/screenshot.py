"""Save screenshots of the real app to shots/. Needs no display.

Usage: screenshot.py [game|dialogs]
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.environ["QT_QPA_PLATFORM"] == "offscreen":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))

from PySide6.QtCore import QSettings
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlExpression, qmlContext
from PySide6.QtQuick import QQuickWindow  # noqa: F401, gives the window its grabWindow method

from kibitz.__main__ import load
from kibitz.controller import Controller

GAME = "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 f3g5 d7d5 e4d5 f6d5 g5f7 e8f7 d1f3 f7e6 b1c3 c6b4 a2a3 b4c2 e1d1 c2a1"

gui = QGuiApplication([])
app = Controller(settings=QSettings(os.path.join(tempfile.mkdtemp(), "shots.ini"), QSettings.Format.IniFormat))
view = load(app)
win = view.rootObjects()[0]
out = root / "shots"
out.mkdir(exist_ok=True)


def wait(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        gui.processEvents()
        time.sleep(0.005)


def shot(name):
    wait(0.5)
    win.grabWindow().save(str(out / f"{name}.png"))


def js(code):
    QQmlExpression(qmlContext(win), win, code).evaluate()


def game():
    app.newGame("white", "engine", 1600)
    wait(0.8); shot("start")
    app.newGame("white", "manual", 1600)
    for move in GAME.split():
        app.playUci(move)
    app.checkGame()
    while app.reviewing:
        wait(0.05)
    app.goTo(14); wait(0.5); shot("game-toast")
    wait(3.5); shot("game")
    app.goTo(12); wait(0.5); shot("knight")
    win.resize(900, 640); wait(0.3); shot("small")
    win.resize(1180, 800); app.setPlayerColour("black"); app.goTo(13); wait(0.5); shot("black")


def dialogs():
    app.newGame("white", "manual", 1600)
    app.loadFen("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3", "white"); shot("checkmate")
    js("newGame.open()"); shot("newgame"); js("newGame.close()")
    js("editor.open()"); shot("editor")
    js("editor.colour = 'black'"); shot("editor-black")
    win.resize(900, 640); shot("editor-small"); js("editor.close()")
    win.resize(1180, 800); app.loadFen("8/P6k/8/8/8/8/8/K7 w - - 0 1", "white"); wait(0.3)
    js("board.promotion.show('a7', 'a8')"); shot("promotion")


try:
    for scene in ([game, dialogs] if len(sys.argv) < 2 else [globals()[sys.argv[1]]]):
        scene()
finally:
    app.shutdown()
    del view
