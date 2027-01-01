"""The object QML talks to. Owns the game and the three Stockfish workers."""
from __future__ import annotations

import datetime
import random

import chess
from PySide6.QtCore import (Property, QAbstractListModel, QModelIndex, QObject, QSettings, Qt, QTimer, QUrl, Signal,
                            Slot)
from PySide6.QtGui import QGuiApplication

from .engine import Analyser, Opponent, Reviewer
from .game import Game, parse_fen, result_of
from .review import format_score, label, win_chance

MIN_LABEL_DEPTH = 12
MAX_TEXT = 2_000_000
ENGINE_NAME = "Stockfish 19"


def _code(piece: chess.Piece) -> str:
    return ("w" if piece.color else "b") + piece.symbol().upper()


def _decided(result: tuple[str, str]) -> dict:
    """Evaluation entry for a finished game."""
    return {"text": result[0].replace("1/2-1/2", "½-½"), "chance": {"1-0": 1.0, "0-1": -1.0}.get(result[0], 0.0),
            "depth": 99, "best": "", "uci": ""}


def _name(colour: chess.Color) -> str:
    return "white" if colour else "black"


class PieceModel(QAbstractListModel):
    """Pieces on the board. A moved piece keeps its row, so the view can animate it."""
    ID, CODE, SQUARE = (Qt.ItemDataRole.UserRole + i for i in range(1, 4))

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.rows: list[dict] = []
        self._next = 0

    def roleNames(self) -> dict:
        return {self.ID: b"pieceId", self.CODE: b"code", self.SQUARE: b"square"}

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index: QModelIndex, role: int = 0):
        key = {self.ID: "id", self.CODE: "code", self.SQUARE: "square"}.get(role)
        return self.rows[index.row()][key] if key and index.isValid() else None

    def sync(self, board: chess.Board) -> None:
        """Change as few rows as possible to match the board."""
        want = {sq: _code(p) for sq, p in board.piece_map().items()}
        loose = []
        for row in self.rows:
            sq = chess.parse_square(row["square"])
            if want.get(sq) == row["code"]:
                del want[sq]
            else:
                loose.append(row)
        # Same piece on a new square first, then promotions (pawn to or from a piece of its colour).
        for same in (True, False):
            for sq, code in list(want.items()):
                fits = [r for r in loose if (r["code"] == code if same else
                        r["code"][0] == code[0] and "P" in (r["code"][1], code[1]))]
                if fits:
                    row = min(fits, key=lambda r: chess.square_distance(chess.parse_square(r["square"]), sq))
                    loose.remove(row)
                    del want[sq]
                    row["code"], row["square"] = code, chess.square_name(sq)
                    at = self.index(self.rows.index(row))
                    self.dataChanged.emit(at, at, [self.CODE, self.SQUARE])
        for row in loose:
            at = self.rows.index(row)
            self.beginRemoveRows(QModelIndex(), at, at)
            del self.rows[at]
            self.endRemoveRows()
        if want:
            self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows) + len(want) - 1)
            for sq, code in want.items():
                self._next += 1
                self.rows.append({"id": self._next, "code": code, "square": chess.square_name(sq)})
            self.endInsertRows()


class Controller(QObject):
    positionChanged = Signal()
    analysisChanged = Signal()
    movesChanged = Signal()
    graphChanged = Signal()
    settingsChanged = Signal()
    thinkingChanged = Signal()
    reviewChanged = Signal()
    stateChanged = Signal()  # follows the position, the settings and the thinking flag
    message = Signal(str, str)

    def __init__(self, parent: QObject | None = None, analyser=None, opponent=None, reviewer=None,
                 settings: QSettings | None = None) -> None:
        super().__init__(parent)
        self._settings = settings or QSettings("kibitz", "kibitz")
        self._player = self._settings.value("colour", "white") != "black"
        self._mode = "manual" if self._settings.value("mode", "engine") == "manual" else "engine"
        self._elo = int(self._settings.value("elo", 1600))
        self._hints = str(self._settings.value("hints", "true")).lower() == "true"
        self._flipped = not self._player

        self._game = Game()
        self._board = self._game.board
        self._final: tuple[str, str] | None = None   # how the game ended, after its last move
        self._result: tuple[str, str] | None = None  # the same, but only while that position is shown
        self._captured = self._game.captured()
        self._sans: list[str] = []
        self._fens: list[str] = []
        self._evals: dict[str, dict] = {}
        self._lines: list[dict] = []
        self._moves: list[dict] = []
        self._graph: list[dict] = []
        self._token = self._token_analysis = 0
        self._think_token = self._review_token = -1
        self._thinking = self._reviewing = False
        self._progress = 0.0
        self._model = PieceModel(self)

        self._analyser = analyser or Analyser()
        self._opponent = opponent or Opponent()
        self._reviewer = reviewer or Reviewer()
        self._analyser.updated.connect(self._on_lines)
        self._opponent.move_ready.connect(self._on_reply)
        self._reviewer.evaluated.connect(self._on_reviewed)
        self._reviewer.done.connect(self._on_review_done)
        self._analyser.failed.connect(lambda text: self.message.emit("error", text))
        self._opponent.failed.connect(self._on_opponent_failed)
        self._reviewer.failed.connect(self._on_reviewer_failed)
        for part in (self.positionChanged, self.settingsChanged, self.thinkingChanged):
            part.connect(self.stateChanged)
        self._game_changed()
        QTimer.singleShot(0, self._maybe_reply)

    def shutdown(self) -> None:
        for worker in (self._analyser, self._opponent, self._reviewer):
            worker.close()

    # Internals

    def _next_token(self) -> int:
        self._token += 1
        return self._token

    def _game_changed(self) -> None:
        """The list of moves changed."""
        self._stop_review()
        self._sans = self._game.san_list()
        self._fens = self._game.fens()
        self._final = result_of(self._game.board_at(len(self._game.moves)))
        self._position_changed()

    def _position_changed(self) -> None:
        """The cursor moved, or the game changed."""
        self._stop_thinking()
        self._board = self._game.board
        # A game that went on past a repetition did not end there.
        self._result = self._final if self._game.ply == len(self._game.moves) else None
        self._captured = self._game.captured()
        self._lines = []
        self._model.sync(self._board)
        self._rebuild()
        self.positionChanged.emit()
        self.analysisChanged.emit()
        self._analyse()

    def _analyse(self) -> None:
        self._token_analysis = self._next_token()
        if self._result or self._reviewing:
            self._analyser.stop()
        else:
            self._analyser.analyse(self._token_analysis, self._board)

    def _rebuild(self) -> None:
        """Recompute labels and the graph, and tell QML only about real changes."""
        evals = [self._evals.get(f) for f in self._fens]
        if self._final:
            evals[-1] = _decided(self._final)
        moves = []
        for i, san in enumerate(self._sans):
            a, b = evals[i], evals[i + 1]
            mark = ""
            if a and b and min(a["depth"], b["depth"]) >= MIN_LABEL_DEPTH and a["uci"] != self._game.moves[i].uci():
                mark = label(a["chance"], b["chance"], self._game.turn_at(i))
            moves.append({"ply": i + 1, "san": san, "label": mark, "better": a["best"] if mark else ""})
        graph = [{"ply": i, "known": bool(e), "chance": round(e["chance"], 3) if e else 0.0,
                  "label": moves[i - 1]["label"] if i else ""} for i, e in enumerate(evals)]
        if moves != self._moves:
            self._moves = moves
            self.movesChanged.emit()
        if graph != self._graph:
            self._graph = graph
            self.graphChanged.emit()

    def _remember(self, ply: int, line: dict) -> None:
        old = self._evals.get(self._fens[ply])
        if old and old["depth"] > line["depth"]:
            return
        self._evals[self._fens[ply]] = {"text": line["text"] or format_score(line["cp"], line["mate"]),
                                        "chance": win_chance(line["cp"], line["mate"]), "depth": line["depth"],
                                        "best": line["san"], "uci": line["uci"]}

    def _stop_thinking(self) -> None:
        self._think_token = -1
        if self._thinking:
            self._thinking = False
            self._opponent.stop()
            self.thinkingChanged.emit()

    def _stop_review(self) -> None:
        self._review_token = -1
        if self._reviewing:
            self._reviewing = False
            self._reviewer.stop()
            self.reviewChanged.emit()

    def _engines_turn(self) -> bool:
        return self._mode == "engine" and not self._result and self._board.turn != self._player

    def _maybe_reply(self) -> None:
        if self._engines_turn() and not self._thinking:
            self._thinking = True
            self._think_token = self._next_token()
            self._opponent.think(self._think_token, self._board, self._elo or None)
            self.thinkingChanged.emit()

    def _play(self, uci: str) -> bool:
        try:
            self._game.play(uci)
        except ValueError:
            return False
        self._game_changed()
        return True

    def _previous_turn(self) -> int:
        """Where take back goes, or -1."""
        if self._mode == "manual":
            return self._game.ply - 1
        return next((p for p in range(self._game.ply - 1, -1, -1) if self._game.turn_at(p) == self._player), -1)

    def _next_turn(self) -> int:
        end = len(self._game.moves)
        if self._game.ply >= end:
            return -1
        if self._mode == "manual":
            return self._game.ply + 1
        return next((p for p in range(self._game.ply + 1, end) if self._game.turn_at(p) == self._player), end)

    # Results from the workers

    def _on_lines(self, token: int, lines: list, depth: int) -> None:
        if token != self._token_analysis or not lines:
            return
        self._lines = lines
        self._remember(self._game.ply, lines[0])
        self._rebuild()
        self.analysisChanged.emit()

    def _on_reply(self, token: int, uci: str) -> None:
        if token != self._think_token:
            return
        self._thinking = False
        self._think_token = -1
        self.thinkingChanged.emit()
        self._play(uci)

    def _on_reviewed(self, token: int, ply: int, line: dict) -> None:
        if token != self._review_token:
            return
        self._evals.pop(self._fens[ply], None)  # one depth for the whole game keeps labels fair
        self._remember(ply, line)
        self._progress = (ply + 1) / len(self._fens)
        self._rebuild()
        self.analysisChanged.emit()
        self.reviewChanged.emit()

    def _on_review_done(self, token: int) -> None:
        if token != self._review_token:
            return
        self._stop_review()
        self._analyse()
        counts = [sum(m["label"] == kind for m in self._moves) for kind in ("blunder", "mistake", "inaccuracy")]
        names = ("blunder", "mistake"), ("blunders", "mistakes")
        text = ", ".join(f"{n} {names[n != 1][i]}" for i, n in enumerate(counts[:2]))
        self.message.emit("info", f"Game checked: {text}, {counts[2]} {'inaccuracy' if counts[2] == 1 else 'inaccuracies'}")

    def _on_opponent_failed(self, text: str) -> None:
        self._stop_thinking()
        self.message.emit("error", text)

    def _on_reviewer_failed(self, text: str) -> None:
        self.cancelCheck()
        self.message.emit("error", text)

    # Properties

    pieceModel = Property(QObject, lambda s: s._model, constant=True)
    engineName = Property(str, lambda s: ENGINE_NAME, constant=True)

    turn = Property(str, lambda s: _name(s._board.turn), notify=positionChanged)
    fen = Property(str, lambda s: s._board.fen(), notify=positionChanged)
    ply = Property(int, lambda s: s._game.ply, notify=positionChanged)
    canBack = Property(bool, lambda s: s._game.ply > 0, notify=positionChanged)
    canForward = Property(bool, lambda s: s._game.ply < len(s._game.moves), notify=positionChanged)
    capturedByWhite = Property(list, lambda s: ["b" + c.upper() for c in s._captured["white"]], notify=positionChanged)
    capturedByBlack = Property(list, lambda s: ["w" + c.upper() for c in s._captured["black"]], notify=positionChanged)
    advantage = Property(int, lambda s: s._captured["advantage"], notify=positionChanged)
    blackStarts = Property(bool, lambda s: not s._game.turn_at(0), notify=positionChanged)
    firstMoveNumber = Property(int, lambda s: s._game.board_at(0).fullmove_number, notify=positionChanged)

    @Property(str, notify=positionChanged)
    def lastFrom(self) -> str:
        return chess.square_name(self._board.peek().from_square) if self._board.move_stack else ""

    @Property(str, notify=positionChanged)
    def lastTo(self) -> str:
        return chess.square_name(self._board.peek().to_square) if self._board.move_stack else ""

    @Property(str, notify=positionChanged)
    def checkSquare(self) -> str:
        return chess.square_name(self._board.king(self._board.turn)) if self._board.is_check() else ""

    @Property(str, notify=positionChanged)
    def resultText(self) -> str:
        if not self._result:
            return ""
        score, reason = self._result
        return f"{reason}. " + {"1-0": "White wins", "0-1": "Black wins"}.get(score, "Draw")

    playerColour = Property(str, lambda s: _name(s._player), notify=settingsChanged)
    flipped = Property(bool, lambda s: s._flipped, notify=settingsChanged)
    mode = Property(str, lambda s: s._mode, notify=settingsChanged)
    elo = Property(int, lambda s: s._elo, notify=settingsChanged)
    hints = Property(bool, lambda s: s._hints, notify=settingsChanged)
    thinking = Property(bool, lambda s: s._thinking, notify=thinkingChanged)
    reviewing = Property(bool, lambda s: s._reviewing, notify=reviewChanged)
    reviewProgress = Property(float, lambda s: s._progress, notify=reviewChanged)
    moves = Property(list, lambda s: s._moves, notify=movesChanged)
    graph = Property(list, lambda s: s._graph, notify=graphChanged)

    userCanMove = Property(bool, lambda s: not s._result and (s._mode == "manual" or s._board.turn == s._player),
                           notify=stateChanged)
    canTakeBack = Property(bool, lambda s: s._previous_turn() >= 0, notify=stateChanged)
    canRedo = Property(bool, lambda s: s._next_turn() >= 0, notify=stateChanged)
    canEngineMove = Property(bool, lambda s: s._engines_turn() and not s._thinking, notify=stateChanged)
    myTurn = Property(bool, lambda s: not s._result and s._board.turn == s._player, notify=stateChanged)

    @Property(list, notify=analysisChanged)
    def lines(self) -> list:
        if not self._hints or self._result or self._board.turn != self._player:
            return []
        return [{"uci": l["uci"], "from": l["uci"][:2], "to": l["uci"][2:4], "san": l["san"],
                 "pv": " ".join(l["pv"][1:]), "text": l["text"], "depth": l["depth"]} for l in self._lines]

    def _eval(self) -> dict:
        if self._result:
            return _decided(self._result)
        if self._lines:  # match the best moves on screen
            best = self._lines[0]
            return {"text": best["text"], "chance": win_chance(best["cp"], best["mate"])}
        return self._evals.get(self._fens[self._game.ply]) or {}

    evalText = Property(str, lambda s: s._eval().get("text", ""), notify=analysisChanged)
    evalChance = Property(float, lambda s: s._eval().get("chance", 0.0), notify=analysisChanged)
    evalKnown = Property(bool, lambda s: bool(s._eval()), notify=analysisChanged)
    depth = Property(int, lambda s: s._lines[0]["depth"] if s._lines else 0, notify=analysisChanged)

    # Playing

    @Slot(str, result="QVariantList")
    def legalTargets(self, square: str) -> list:
        if not self.userCanMove:
            return []
        board, origin = self._board, chess.parse_square(square)
        found = {chess.square_name(m.to_square): board.is_capture(m) for m in board.legal_moves if m.from_square == origin}
        return [{"square": s, "capture": c} for s, c in found.items()]

    @Slot(str, str, result=bool)
    def needsPromotion(self, frm: str, to: str) -> bool:
        return self._game.needs_promotion(frm, to)

    @Slot(str, str, str, result=bool)
    def play(self, frm: str, to: str, promotion: str) -> bool:
        return self.playUci(frm + to + promotion)

    @Slot(str, result=bool)
    def playUci(self, uci: str) -> bool:
        if not self.userCanMove or not self._play(uci):
            return False
        self._maybe_reply()
        return True

    @Slot()
    def engineMove(self) -> None:
        self._maybe_reply()

    def _go(self, ply: int) -> None:
        if 0 <= ply <= len(self._game.moves) and ply != self._game.ply:
            self._game.go_to(ply)
            self._position_changed()

    @Slot()
    def takeBack(self) -> None:
        self._go(self._previous_turn())

    @Slot()
    def redo(self) -> None:
        self._go(self._next_turn())

    @Slot()
    def stepBack(self) -> None:
        self._go(self._game.ply - 1)

    @Slot()
    def stepForward(self) -> None:
        self._go(self._game.ply + 1)

    @Slot(int)
    def goTo(self, ply: int) -> None:
        self._go(max(0, min(len(self._game.moves), ply)))

    # Settings

    def _settings_changed(self) -> None:
        for key, value in (("colour", _name(self._player)), ("mode", self._mode), ("elo", self._elo),
                           ("hints", "true" if self._hints else "false")):
            self._settings.setValue(key, value)
        self.settingsChanged.emit()
        self.analysisChanged.emit()

    @Slot()
    def flip(self) -> None:
        self._flipped = not self._flipped
        self.settingsChanged.emit()

    @Slot(bool)
    def setHints(self, on: bool) -> None:
        self._hints = on
        self._settings_changed()

    @Slot(int)
    def setElo(self, elo: int) -> None:
        self._elo = 0 if elo <= 0 else max(1320, min(3190, elo))
        self._settings_changed()

    @Slot(str)
    def setMode(self, mode: str) -> None:
        if mode in ("engine", "manual") and mode != self._mode:
            self._mode = mode
            self._stop_thinking()
            self._settings_changed()
            self._maybe_reply()

    @Slot(str)
    def setPlayerColour(self, colour: str) -> None:
        """Change sides in the middle of a game."""
        if (colour == "white") != self._player:
            self._player = colour == "white"
            self._flipped = not self._player
            self._stop_thinking()
            self._settings_changed()
            self._maybe_reply()

    def _begin(self, game: Game, colour: str) -> None:
        if colour == "random":
            colour = random.choice(("white", "black"))
        if colour in ("white", "black"):
            self._player = colour == "white"
            self._flipped = not self._player
        self._game = game
        self._evals.clear()
        self._game_changed()
        self._settings_changed()

    @Slot(str, str, int)
    def newGame(self, colour: str, mode: str, elo: int) -> None:
        self._mode = "manual" if mode == "manual" else "engine"
        self._elo = 0 if elo <= 0 else max(1320, min(3190, elo))
        self._begin(Game(), colour)
        self._maybe_reply()

    # Checking a whole game

    @Slot()
    def checkGame(self) -> None:
        if not self._game.moves or self._reviewing:
            return
        self._stop_thinking()
        self._analyser.stop()
        self._reviewing, self._progress = True, 0.0
        self._review_token = self._next_token()
        self._reviewer.review(self._review_token, self._game.boards())
        self.reviewChanged.emit()

    @Slot()
    def cancelCheck(self) -> None:
        if self._reviewing:
            self._stop_review()
            self._analyse()

    # Loading and saving

    @Slot(str, str, result=bool)
    def loadFen(self, fen: str, colour: str) -> bool:
        try:
            game = Game(fen)
        except ValueError as exc:
            self.message.emit("error", str(exc))
            return False
        self._begin(game, colour)
        self._maybe_reply()
        return True

    def _load_pgn(self, text: str) -> bool:
        if len(text) >= MAX_TEXT:
            self.message.emit("error", "That is too large to open")
            return False
        try:
            game = Game.from_pgn(text)
        except ValueError as exc:
            self.message.emit("error", str(exc))
            return False
        self._mode = "manual"  # an opened game is for study, so Stockfish doesn't add moves to it
        self._begin(game, "")
        self.message.emit("info", "Opened the first game. Save it under a new name to keep the others" if game.more_games
                          else "Game opened. Press Check game to find the mistakes")
        return True

    @Slot(QUrl, result=bool)
    def openFile(self, url: QUrl) -> bool:
        try:
            with open(url.toLocalFile(), encoding="utf-8", errors="replace") as file:
                text = file.read(MAX_TEXT)
        except OSError as exc:
            self.message.emit("error", f"Could not open the file: {exc.strerror}")
            return False
        return self._load_pgn(text)

    def _pgn(self) -> str:
        rival = "Opponent" if self._mode == "manual" else ENGINE_NAME + (f" ({self._elo})" if self._elo else "")
        names = ("You", rival) if self._player else (rival, "You")
        return self._game.to_pgn({"Event": "Kibitz game", "Site": "?", "Date": datetime.date.today().strftime("%Y.%m.%d"),
                                  "White": names[0], "Black": names[1]})

    @Slot(QUrl, result=bool)
    def saveFile(self, url: QUrl) -> bool:
        path = url.toLocalFile()
        if not path.lower().endswith(".pgn"):
            path += ".pgn"
        text = self._pgn()  # before the file is opened, so an error can't leave it empty
        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write(text)
        except OSError as exc:
            self.message.emit("error", f"Could not save the file: {exc.strerror}")
            return False
        self.message.emit("info", "Game saved")
        return True

    @Slot()
    def copyFen(self) -> None:
        QGuiApplication.clipboard().setText(self._board.fen())
        self.message.emit("info", "Position copied")

    @Slot()
    def copyPgn(self) -> None:
        QGuiApplication.clipboard().setText(self._pgn())
        self.message.emit("info", "Game copied")

    @Slot(result=bool)
    def paste(self) -> bool:
        text = QGuiApplication.clipboard().text().strip()
        if not text:
            self.message.emit("error", "The clipboard is empty")
            return False
        if text.split()[0].count("/") == 7:
            return self.loadFen(text, "")
        return self._load_pgn(text)

    # Position editor

    @Slot(str, result="QVariantMap")
    def editorPieces(self, fen: str) -> dict:
        try:
            board = chess.Board(fen.strip())
        except ValueError:
            return {}
        return {chess.square_name(sq): _code(p) for sq, p in board.piece_map().items()}

    @Slot("QVariantMap", str, str, result=str)
    def editorFen(self, pieces: dict, turn: str, castling: str) -> str:
        board = chess.Board(None)
        for square, code in pieces.items():
            if code:
                board.set_piece_at(chess.parse_square(square),
                                   chess.Piece.from_symbol(code[1] if code[0] == "w" else code[1].lower()))
        board.turn = turn != "black"
        board.set_castling_fen(castling or "-")
        board.castling_rights = board.clean_castling_rights()
        return board.fen()

    @Slot(str, result=str)
    def fenError(self, fen: str) -> str:
        try:
            parse_fen(fen)
        except ValueError as exc:
            return str(exc)
        return ""
