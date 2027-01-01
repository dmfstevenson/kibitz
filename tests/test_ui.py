"""Mouse and keyboard tests on the real window, with fake engines."""
import pytest
from PySide6.QtCore import QPointF, QSettings, Qt, qInstallMessageHandler
from PySide6.QtQml import QQmlExpression, qmlContext
from PySide6.QtQuick import QQuickWindow  # noqa: F401, registers the window type
from PySide6.QtTest import QTest

from kibitz.__main__ import load
from kibitz.controller import Controller
from test_controller import Fake, analyse, line, sans


@pytest.fixture
def ui(qt, pump, tmp_path):
    problems = []
    old = qInstallMessageHandler(lambda kind, ctx, text: problems.append(text))
    c = Controller(None, Fake(), Fake(), Fake(), QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat))
    c.newGame("white", "manual", 1600)
    view = load(c)
    win = view.rootObjects()[0]
    pump(seconds=0.2)

    class UI:
        app, window = c, win

        def js(self, code):
            return QQmlExpression(qmlContext(win), win, code).evaluate()[0]

        def item(self, name):
            todo = [win.contentItem()]
            while todo:
                it = todo.pop()
                if it.objectName() == name:
                    return it
                todo += it.childItems()
            raise KeyError(name)

        def at(self, item, fx=0.5, fy=0.5):
            return item.mapToScene(QPointF(item.width() * fx, item.height() * fy)).toPoint()

        def square(self, s):
            return self.js(f"board.mapToItem(null, board.centre('{s}'))").toPoint()

        def click(self, p, button=Qt.MouseButton.LeftButton):
            QTest.mouseClick(win, button, Qt.KeyboardModifier.NoModifier, p)
            pump(seconds=0.03)

        def drag(self, a, b):
            QTest.mousePress(win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
            for i in range(1, 6):
                QTest.mouseMove(win, a + (b - a) * (i / 5)); pump(seconds=0.01)
            QTest.mouseRelease(win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
            pump(seconds=0.03)

        def key(self, k, mod=Qt.KeyboardModifier.NoModifier):
            QTest.keyClick(win, k, mod); pump(seconds=0.03)
    yield UI()
    del view
    qInstallMessageHandler(old)
    assert problems == []


def test_click_and_drag_moves(ui):
    ui.click(ui.square("e2")); ui.click(ui.square("e4"))
    assert sans(ui.app) == ["e4"]
    ui.drag(ui.square("e7"), ui.square("e5"))
    assert sans(ui.app) == ["e4", "e5"]
    ui.drag(ui.square("g1"), ui.square("g5"))  # not legal
    ui.app.flip(); ui.click(ui.square("g1")); ui.click(ui.square("f3"))
    assert sans(ui.app) == ["e4", "e5", "Nf3"]


def test_promotion_picker(ui):
    ui.app.loadFen("8/P6k/8/8/8/8/8/K7 w - - 0 1", "white")
    ui.drag(ui.square("a7"), ui.square("a8"))
    assert sans(ui.app) == []
    ui.click(ui.square("a7"))  # second choice, a knight
    assert sans(ui.app) == ["a8=N"]


def test_keys(ui):
    for m in ("e2e4", "e7e5", "g1f3"):
        ui.app.playUci(m)
    ctrl = Qt.KeyboardModifier.ControlModifier
    for key, mod, ply in ((Qt.Key.Key_Left, None, 2), (Qt.Key.Key_Home, None, 0), (Qt.Key.Key_Right, None, 1),
                          (Qt.Key.Key_End, None, 3), (Qt.Key.Key_Z, ctrl, 2), (Qt.Key.Key_Y, ctrl, 3)):
        ui.key(key, mod or Qt.KeyboardModifier.NoModifier)
        assert ui.app.ply == ply
    ui.key(Qt.Key.Key_F); assert ui.app.flipped
    ui.key(Qt.Key.Key_H); assert not ui.app.hints


def test_clicking_a_best_move_plays_it(ui):
    analyse(ui.app, line(), line("d2d4", "d4"))
    ui.click(ui.at(ui.item("best-1")))
    assert sans(ui.app) == ["d4"]


def test_new_game_as_black(ui, pump):
    ui.js("newGame.open()"); pump(seconds=0.3)
    ui.click(ui.at(ui.item("colour-black"))); ui.click(ui.at(ui.item("start")))
    assert ui.app.playerColour == "black" and ui.app.flipped


def test_position_editor(ui, pump):
    ui.js("editor.open()"); pump(seconds=0.3)
    ui.js("editor.pieces = ({}), editor.refresh()")
    assert ui.js("editor.error") != ""
    grid = ui.js("editor.contentItem")
    cell = ui.js("editor.cell")
    def sq(s): return grid.mapToScene(QPointF((ord(s[0]) - 96.5) * cell, (8.5 - int(s[1])) * cell)).toPoint()
    ui.drag(ui.at(ui.item("tool-wK")), sq("e1"))
    ui.drag(ui.at(ui.item("tool-bK")), sq("e8"))
    ui.click(ui.at(ui.item("tool-wP"))); ui.click(sq("a2")); ui.click(sq("b2")); ui.click(sq("c2"))
    ui.click(sq("b2"), Qt.MouseButton.RightButton)
    ui.click(ui.at(ui.item("tool-wP")))  # put the tool away
    ui.drag(sq("c2"), sq("c3"))
    ui.click(ui.at(ui.item("usePosition")))
    assert ui.app.fen.split()[0] == "4k3/8/8/8/8/2P5/P7/4K3"


def test_position_editor_turns_for_black(ui, pump):
    ui.js("editor.open()"); pump(seconds=0.3)
    ui.js("editor.colour = 'black'")
    grid, cell = ui.js("editor.contentItem"), ui.js("editor.cell")
    def sq(s): return grid.mapToScene(QPointF((104.5 - ord(s[0])) * cell, (int(s[1]) - 0.5) * cell)).toPoint()
    ui.drag(sq("e7"), sq("e5"))
    ui.click(sq("a2"), Qt.MouseButton.RightButton)
    ui.click(ui.at(ui.item("usePosition")))
    assert ui.app.fen.split()[0] == "rnbqkbnr/pppp1ppp/8/4p3/8/8/1PPPPPPP/RNBQKBNR"
    assert ui.app.playerColour == "black" and ui.app.flipped


def test_escape_closes_dialogs(ui, pump):
    for name in ("newGame", "editor"):
        ui.js(f"{name}.open()"); pump(seconds=0.3)
        ui.key(Qt.Key.Key_Escape); pump(seconds=0.3)
        assert not ui.js(f"{name}.visible")
    ui.key(Qt.Key.Key_F); assert ui.app.flipped


def test_editor_escape_while_dragging(ui, pump):
    ui.js("editor.open()"); pump(seconds=0.3)
    grid, cell = ui.js("editor.contentItem"), ui.js("editor.cell")
    at = grid.mapToScene(QPointF(4.5 * cell, 6.5 * cell)).toPoint()
    QTest.mousePress(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    QTest.mouseMove(ui.window, at + (at - at) + QPointF(0, -cell).toPoint()); pump(seconds=0.05)
    assert ui.js("editor.held") == "wP"
    ui.key(Qt.Key.Key_Escape); pump(seconds=0.3)
    QTest.mouseRelease(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    ui.js("editor.open()"); pump(seconds=0.3)
    assert ui.js("editor.held") == "" and ui.js("editor.heldFrom") == ""


def test_editor_keeps_an_untouched_position(ui, pump):
    fen = "r3k2r/8/8/8/3pP3/8/8/R3K2R b KQkq e3 7 15"
    ui.app.loadFen(fen, "white")
    ui.js("editor.open()"); pump(seconds=0.3)
    ui.click(ui.at(ui.item("usePosition")))
    assert ui.app.fen == fen


def test_editor_castling_buttons_follow_the_king(ui, pump):
    ui.js("editor.open()"); pump(seconds=0.3)
    grid, cell = ui.js("editor.contentItem"), ui.js("editor.cell")
    def sq(s): return grid.mapToScene(QPointF((ord(s[0]) - 96.5) * cell, (8.5 - int(s[1])) * cell)).toPoint()
    ui.drag(sq("e1"), sq("e3"))
    assert ui.js("editor.castling") == "kq"


@pytest.mark.parametrize("tool", ["", "wP", "wQ"])
def test_editor_double_click_removes(ui, pump, tool):
    ui.js("editor.open()"); pump(seconds=0.3)
    grid, cell = ui.js("editor.contentItem"), ui.js("editor.cell")
    ui.js(f"editor.tool = '{tool}'")
    p = grid.mapToScene(QPointF(4.5 * cell, 6.5 * cell)).toPoint()  # e2
    QTest.mouseDClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p); pump(seconds=0.03)
    assert ui.js("editor.held") == ""
    assert ui.item("fenField").property("text").split()[0] == "rnbqkbnr/pppppppp/8/8/8/8/PPPP1PPP/RNBQKBNR"


def test_a_labelled_move_stays_in_view(ui, pump):
    for m in ["g1f3", "g8f6", "b1c3", "b8c6", "e2e4", "e7e5", "f1c4", "f8c5", "d2d3", "d7d6", "c1g5", "c8g4", "h2h3", "g4h5",
              "a2a3", "a7a6", "b2b4", "c5a7", "g5h4", "h7h6", "h4g3", "h5g6", "d1d2", "d8d7", "a3a4", "a6a5", "b4b5", "c6d4",
              "h3h4", "h6h5"]:
        assert ui.app.playUci(m)
    ui.app.stepBack(); analyse(ui.app, line(cp=0)); ui.app.stepForward(); pump(seconds=0.1)
    analyse(ui.app, line("a1a2", "Ra2", 600)); pump(seconds=0.2)
    assert ui.app.moves[-1]["label"] == "blunder"
    view = ui.item("moveView")
    assert view.property("contentY") + view.height() >= view.property("contentHeight") - 1


def test_practice_from_the_new_game_dialog(ui, pump):
    ui.js("newGame.open()"); pump(seconds=0.3)
    ui.js("newGame.practice = true"); pump(seconds=0.1)
    ui.click(ui.at(ui.item("colour-black"))); ui.click(ui.at(ui.item("opening-Hippo"))); ui.click(ui.at(ui.item("start")))
    assert ui.app.practice == "Hippo" and ui.app.playerColour == "black"
    ui.app.playUci("e2e4"); ui.app.playUci("e7e5")
    assert ui.app.strayed == "e5"  # waits for the check of the setup
    ui.app.practise("Caro-Kann", "black", "manual", 1600, 1); ui.app.playUci("e2e4"); ui.app.playUci("e7e5"); pump(seconds=0.1)
    assert "Book is c6" in ui.app.coach
    ui.click(ui.at(ui.item("strayBack"))); assert ui.app.ply == 1 and not ui.app.strayed
    ui.app.playUci("e7e5"); pump(seconds=0.1)
    ui.click(ui.at(ui.item("strayOn"))); assert ui.app.ply == 2 and ui.app.practiceDone; pump(seconds=0.1)
    ui.click(ui.at(ui.item("again"))); assert ui.app.ply == 0 and ui.app.practice == "Caro-Kann"
