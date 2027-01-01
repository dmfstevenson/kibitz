import chess
import pytest
from PySide6.QtCore import QObject, QSettings, QUrl, Signal
from PySide6.QtGui import QGuiApplication

from kibitz import openings
from kibitz.controller import Controller


class Fake(QObject):
    updated = Signal(int, object, int)
    finished = Signal(int)
    move_ready = Signal(int, str)
    evaluated = Signal(int, int, object)
    done = Signal(int)
    failed = Signal(str)

    def __init__(self):
        super().__init__()
        self.calls, self.stops = [], 0

    def analyse(self, *a): self.calls.append(a)
    think = review = analyse
    def stop(self): self.stops += 1
    def close(self): pass


def line(uci="e2e4", san="e4", cp=20, mate=None, depth=15):
    return {"uci": uci, "san": san, "pv": [san, "x"], "cp": cp, "mate": mate, "text": "t", "depth": depth}


@pytest.fixture
def new(qt, tmp_path):
    def build(colour="white", mode="engine"):
        s = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
        c = Controller(None, Fake(), Fake(), Fake(), s)
        c.errors = []
        c.message.connect(lambda k, t: c.errors.append(t) if k == "error" else None)
        c.newGame(colour, mode, 1500)
        return c
    return build


def reply(c, uci):
    c._opponent.move_ready.emit(c._opponent.calls[-1][0], uci)


def analyse(c, *lines):
    c._analyser.updated.emit(c._analyser.calls[-1][0], list(lines), lines[0]["depth"])


def sans(c):
    return [m["san"] for m in c.moves]


def ids(c):
    return {r["square"]: r["id"] for r in c.pieceModel.rows}


def test_reply_only_after_a_move(new):
    c = new()
    assert not c._opponent.calls
    assert c.play("e2", "e4", "") and c.thinking and not c.userCanMove
    assert not c.play("d2", "d4", "") and not c.play("e7", "e5", "")
    reply(c, "e7e5")
    assert sans(c) == ["e4", "e5"] and c.userCanMove and not c.thinking
    n = len(c._opponent.calls)
    c.stepBack(); c.stepBack(); c.stepForward()
    assert len(c._opponent.calls) == n and c.canEngineMove
    c.engineMove(); assert len(c._opponent.calls) == n + 1 and c.thinking


def test_black_gets_an_opening_move_and_keeps_it(new):
    c = new("black")
    assert c.flipped and c.thinking
    reply(c, "e2e4")
    assert not c.canTakeBack
    c.takeBack(); assert c.ply == 1


def test_take_back_while_thinking(new):
    c = new(); c.play("e2", "e4", "")
    token = c._opponent.calls[-1][0]
    c.takeBack()
    assert c.ply == 0 and not c.thinking and c.userCanMove
    c._opponent.move_ready.emit(token, "e7e5")
    assert c.ply == 0 and sans(c) == ["e4"]


def test_take_back_and_redo_by_full_turns(new):
    c = new(); c.play("e2", "e4", ""); reply(c, "e7e5")
    c.takeBack(); assert c.ply == 0 and c.canRedo and not c.canTakeBack
    c.redo(); assert c.ply == 2 and not c.canRedo
    c.takeBack(); c.play("d2", "d4", ""); assert sans(c) == ["d4"]
    m = new(mode="manual"); m.play("e2", "e4", ""); m.play("e7", "e5", "")
    m.takeBack(); assert m.ply == 1 and not m._opponent.calls


def test_switching_mode_and_side(new):
    c = new(mode="manual"); c.play("e2", "e4", "")
    c.setMode("engine"); assert c.thinking
    c.setMode("manual"); assert not c.thinking and c.userCanMove
    c.setMode("engine"); c.setPlayerColour("black"); assert not c.thinking and c.userCanMove and c.flipped


def test_lines_only_on_my_turn_with_hints(new):
    c = new(mode="manual"); analyse(c, line())
    assert c.lines[0]["from"] == "e2" and c.evalText == "t"
    c.setHints(False); assert c.lines == [] and c.evalKnown
    c.setHints(True); old = c._analyser.calls[-1][0]
    c.play("e2", "e4", ""); analyse(c, line("e7e5", "e5")); assert c.lines == [] and c.evalKnown
    before = c.evalChance
    c._analyser.updated.emit(old, [line(cp=900)], 30); assert c.evalChance == before


def test_labels_live(new):
    c = new(mode="manual"); analyse(c, line(cp=30))
    c.play("g2", "g4", ""); analyse(c, line("d7d5", "d5", -150, depth=8)); assert c.moves[0]["label"] == ""
    analyse(c, line("d7d5", "d5", -150, depth=14))
    assert (c.moves[0]["label"], c.moves[0]["better"]) == ("blunder", "e4")
    assert c.graph[1]["known"] and c.graph[1]["label"] == "blunder"


def test_check_game(new):
    c = new(mode="manual"); c.play("f2", "f3", ""); c.play("e7", "e5", ""); c.play("g2", "g4", ""); c.play("d8", "h4", "")
    assert c.resultText == "Checkmate. Black wins" and not c.userCanMove and c.evalText == "0-1"
    c.checkGame(); token, boards = c._reviewer.calls[-1]
    assert len(boards) == 5 and c.reviewing
    for ply, l in enumerate([line(cp=20), line("e7e5", "e5", -60), line("e2e4", "e4", -60), line("d8h4", "Qh4#", None, -1), line("", "", -1000)]):
        c._reviewer.evaluated.emit(token, ply, l)
    assert c.reviewProgress == 1
    c._reviewer.done.emit(token)
    assert [m["label"] for m in c.moves] == ["inaccuracy", "", "blunder", ""] and not c.reviewing
    c.checkGame(); c.cancelCheck(); assert not c.reviewing


def test_piece_ids_survive(new):
    c = new(mode="manual"); start = ids(c)
    for m in ("e2e4", "d7d5", "e4d5", "g8f6", "f1c4", "a7a6", "g1f3", "a6a5", "e1g1"):
        assert c.playUci(m)
    now = ids(c)
    assert now["d5"] == start["e2"] and now["g1"] == start["e1"] and now["f1"] == start["h1"] and len(now) == 31
    c.goTo(0); assert ids(c).keys() == start.keys()
    c.loadFen("8/P6k/8/8/8/8/8/K7 w - - 0 1", "white"); pawn = ids(c)["a7"]
    assert c.needsPromotion("a7", "a8") and c.play("a7", "a8", "q")
    assert ids(c)["a8"] == pawn
    c.takeBack(); assert ids(c)["a7"] == pawn
    c.loadFen("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "white"); pawn = ids(c)["e5"]
    c.play("e5", "d6", ""); assert ids(c)["d6"] == pawn and "d5" not in ids(c)


def test_bad_input_changes_nothing(new):
    c = new(mode="manual"); c.play("e2", "e4", ""); fen = c.fen
    assert not c.loadFen("nope", "white")
    for text in ("", "not chess", "8/8/8/8/8/8/8/8 w - - 0 1"):
        QGuiApplication.clipboard().setText(text); assert not c.paste()
    assert not c.openFile(QUrl.fromLocalFile("/nonexistent.pgn"))
    assert c.fen == fen and len(c.errors) == 5


def test_loading_with_stockfish_to_move(new):
    c = new(); assert c.loadFen("4k3/8/8/8/8/8/4P3/4K3 b - - 0 1", "white") and c.thinking and c.blackStarts


def test_save_and_open(new, tmp_path):
    c = new(); c.play("e2", "e4", ""); reply(c, "c7c5")
    url = QUrl.fromLocalFile(str(tmp_path / "game")); assert c.saveFile(url)
    d = new(); assert d.openFile(QUrl.fromLocalFile(str(tmp_path / "game.pgn")))
    assert sans(d) == ["e4", "c5"] and d.mode == "manual" and d.ply == 2
    c.copyPgn(); assert new().paste()


def test_editor(new):
    c = new(); pieces = c.editorPieces(c.fen)
    assert len(pieces) == 32 and c.editorFen(pieces, "white", "KQkq") == chess.STARTING_FEN
    del pieces["h1"]
    fen = c.editorFen(pieces, "black", "KQkq"); assert " b Qkq " in fen and c.fenError(fen) == ""
    assert "king" in c.fenError(c.editorFen({"a1": "wK"}, "white", ""))
    assert c.fenError("x") and c.fenError("8/8/8/8/8/8/8/8 w - - 0 1")


def test_settings_are_remembered(new, qt, tmp_path):
    new("black", "manual").setElo(2000)
    s = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    c = Controller(None, Fake(), Fake(), Fake(), s)
    assert (c.playerColour, c.mode, c.elo) == ("black", "manual", 2000)


def test_with_real_stockfish(pump, tmp_path):
    c = Controller(settings=QSettings(str(tmp_path / "r.ini"), QSettings.Format.IniFormat))
    try:
        c.newGame("white", "engine", 1320); c.playUci("e2e4")
        assert pump(lambda: c.ply == 2) and pump(lambda: len(c.lines) == 3 and c.depth >= 12)
        c.checkGame(); assert pump(lambda: not c.reviewing)
        assert all(g["known"] for g in c.graph)
    finally:
        c.shutdown()


def test_game_played_past_a_repetition(new):
    c = new(mode="manual")
    QGuiApplication.clipboard().setText("1. Nf3 Nf6 2. Ng1 Ng8 3. Nf3 Nf6 4. Ng1 Ng8 5. e4 e5 6. d4 *")
    assert c.paste()
    c.goTo(8); assert c.resultText == "" and c.userCanMove
    c.checkGame(); token, boards = c._reviewer.calls[-1]
    for ply in range(len(boards)):
        c._reviewer.evaluated.emit(token, ply, line("a2a3", "a3", -500))
    assert {m["label"] for m in c.moves} == {""}


def test_a_draw_does_not_leak_into_the_next_game(new):
    c = new(mode="manual")
    for m in ["g1f3", "g8f6", "f3g1", "f6g8"] * 2:
        c.playUci(m)
    assert c.resultText.endswith("Draw") and c.evalText == "½-½" and c.graph[-1]["known"]
    c.newGame("white", "manual", 1600)
    for m in "g1f3 g8f6 b1c3 b8c6 f3g1 f6g8 c3b1 c6b8".split():
        c.playUci(m)
    assert not c.resultText and not c.evalKnown


def test_failures_only_stop_their_own_work(new):
    c = new(); c.play("e2", "e4", "")
    c._analyser.failed.emit("x"); assert c.thinking
    c._opponent.failed.emit("x"); assert not c.thinking and c.canEngineMove
    c.checkGame(); n = len(c._analyser.calls)
    c._reviewer.failed.emit("x"); assert not c.reviewing and len(c._analyser.calls) == n + 1
    assert len(c.errors) == 3


def checked(c, *cps):
    """Answer the check of the setup moves: the score now, then the score after each of them."""
    token, boards, _ = c._reviewer.calls[-1]
    assert len(boards) == len(cps)
    for i, cp in enumerate(cps):
        c._reviewer.evaluated.emit(token, i, line(cp=cp))
    c._reviewer.done.emit(token)


def settle(c):
    checked(c, *[10] * len(c._reviewer.calls[-1][1]))


def test_practising_a_setup(new):
    c = new(); c.practise("Hippo", "white", "engine", 1600, 10)
    assert c.practice == "Hippo" and c.practiceMove == "Move 1 of 10" and c.lines == [] and not c.thinking
    analyse(c, line()); assert c.lines == []  # still checking
    checked(c, 20, -200, 10, 10, 10, 10, 10)  # g3 would lose something
    assert [l["san"] for l in c.lines] == ["d3"] and c.linesTitle == "Hippo" and "centre" in c.coach
    c.play("a2", "a3", ""); assert not c.strayed and c.thinking  # any order will do
    assert c.coach.startswith("You played a3. ")
    reply(c, "e7e5"); checked(c, 0, *[-900] * 5)
    analyse(c, line("d2d4", "d4")); assert c.linesTitle == "Best moves" and c.lines[0]["san"] == "d4"
    assert "cost you something" in c.coach


def test_leaving_the_opening(new):
    c = new(); c.practise("Italian Game", "white", "engine", 1600, 10)
    n = len(c._opponent.calls)
    c.playUci("d2d4")
    assert c.strayed == "d4" and not c.userCanMove and not c.thinking and not c.canEngineMove
    assert "Book is e4. It takes space" in c.coach and "Queen's Pawn Game" in c.coach
    checked(c, 30, 20); assert "about level with e4" in c.coach
    c.takeBack(); assert not c.strayed and c.userCanMove and [l["san"] for l in c.lines] == ["e4"]
    c.playUci("c2c3"); assert "belongs to this opening, but not at this point" in c.coach
    checked(c, 30, -40); assert "0.7 pawns worse than e4. Black's best reply is e4." in c.coach
    c.playOn(); assert not c.strayed and c.thinking and len(c._opponent.calls) == n + 1
    c.practise("Caro-Kann", "black", "manual", 1600, 10)
    c.playUci("e2e4"); c.playUci("g7g5"); checked(c, 30, 130); assert "1.0 pawns worse than c6" in c.coach
    c._reviewer.failed.emit("x"); c.newGame("white", "manual", 1600); assert not c.strayed and c.coach == ""
    c.practise("Hippo", "white", "engine", 1600, 10); checked(c, 20, 10, 10, 10, -200, 10, 10)
    c.playUci("b2b3" if c._plan_moves[3] == "b2b3" else c._plan_moves[3])
    assert c.strayed and "The setup move here is g3" in c.coach  # part of the setup, but not now


def test_a_quick_move_waits_for_the_setup_check(new):
    c = new(); c.practise("Hippo", "white", "engine", 1600, 10)
    c.playUci("g2g4"); assert c.strayed == "g4" and not c.thinking
    checked(c, *[10] * 7); assert "The setup move here is g3" in c.coach
    c.practise("Hippo", "white", "engine", 1600, 10)
    c.playUci("a2a3"); checked(c, *[10] * 7); assert not c.strayed and c.thinking and "You played a3" in c.coach
    c.practise("Hippo", "white", "engine", 1600, 10)
    c.playUci("g2g3"); checked(c, 10, *[-900] * 6)  # nothing is good, so no praise either
    assert not c.strayed and c.thinking and c.coach == ""


def test_checking_the_game_while_off_book(new):
    c = new(); c.practise("Italian Game", "white", "engine", 1600, 10); c.playUci("d2d4")
    c.checkGame(); c.playOn(); assert c.reviewing and not c.thinking
    c.practise("Italian Game", "white", "engine", 1600, 10); c.playUci("d2d4")
    c.checkGame(); c.cancelCheck(); checked(c, 30, 20); assert "about level" in c.coach
    c.takeBack(); c.playUci("d2d4"); checked(c, 30, 90); assert "Stockfish prefers it to e4" in c.coach
    c.practise("Hippo", "white", "engine", 1600, 10); c._reviewer.failed.emit("x"); assert c.coach == ""
    c.practise("Ruy Lopez", "white", "manual", 1600, 10)
    for m in "e2e4 e7e5 g1f3 b8c6 f1b5 g8f6 d2d3".split():
        c.playUci(m)
    assert "Anti-Berlin" in c.coach or "not in this opening's lines" in c.coach


@pytest.mark.parametrize("colour", ["white", "black"])
def test_practice_stops_after_its_moves(new, colour):
    c = new(); c.practise("Hippo", colour, "engine", 1600, 2)
    mine, theirs = (["g2g3", "d2d3"], ["e7e5", "d7d5"]) if colour == "white" else (["g7g6", "d7d6"], ["e2e4", "d2d4"])
    for m, t in zip(mine, theirs):
        if colour == "black": reply(c, t)
        settle(c)
        assert c.playUci(m)
        if colour == "white": reply(c, t)
    assert c.practiceDone and not c.userCanMove and not c.thinking and not c.canEngineMove and c.lines == []
    c.takeBack(); assert not c.practiceDone and c.userCanMove
    c.redo(); c.keepPlaying(); assert not c.practice and (c.userCanMove if colour == "white" else c.thinking)
    c.practise("Hippo", colour, "engine", 1600, 2); c.playUci(mine[0]); c.practiseAgain()
    assert c.ply == 0 and c.practice == "Hippo" and c.playerColour == colour
    c.newGame("white", "manual", 1600); assert not c.practice


def test_practising_a_line(new, pump, monkeypatch):
    test = openings.Opening("Test", chess.WHITE, lines=("e4 e5 Nf3 Nc6 Bc4",))
    monkeypatch.setitem(openings.NOTES, ("Test", chess.WHITE), {})
    monkeypatch.setattr(openings, "OPENINGS", [test])
    c = new(); n = len(c._opponent.calls); c.practise("Test", "white", "engine", 1600, 10)
    for m, count in (("e2e4", 2), ("g1f3", 4)):
        assert [l["uci"] for l in c.lines] == [m]
        c.playUci(m); assert c.thinking and pump(lambda: c.ply == count)
    c.playUci("f1c4"); assert len(c._opponent.calls) == n + 1  # the line has ended, so Stockfish plays
    c.practise("Test", "white", "engine", 1600, 10); c.playUci("e2e4"); c.takeBack()
    pump(seconds=0.6); assert c.ply == 0  # the reply was cancelled
    c.practise("Test", "white", "manual", 1600, 10); c.playUci("e2e4"); assert c.usualReply == "e5"
