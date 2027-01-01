"""Stockfish workers. Each has one thread and one engine process.

Calls return at once and results arrive as Qt signals. A new request replaces
the running one. Scores are always from White's point of view.
"""
from __future__ import annotations

import os
import shutil
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import chess
import chess.engine
from PySide6.QtCore import QObject, Signal

from .review import format_score

CPUS = os.cpu_count() or 2


def find_engine() -> str:
    """Path of the Stockfish binary, or FileNotFoundError."""
    places = [os.environ.get("KIBITZ_ENGINE", ""),
              str(Path(__file__).resolve().parent.parent / "engine" / "stockfish"),
              str(Path.home() / ".local/share/kibitz/stockfish")]
    for place in places:
        if place and os.access(place, os.X_OK) and os.path.isfile(place):
            return place
    found = shutil.which("stockfish")
    if found:
        return found
    raise FileNotFoundError("Stockfish was not found. Run scripts/fetch-engine.sh")


@dataclass
class _Job:
    token: int
    generation: int = 0
    data: dict[str, Any] = field(default_factory=dict)


def _line(board: chess.Board, info: dict) -> dict:
    """One engine line as a plain dict."""
    score, pv = info["score"].white(), info["pv"]
    cp, mate = score.score(), score.mate()
    walk, sans = board.copy(stack=False), []
    for move in pv[:8]:
        sans.append(walk.san_and_push(move))
    return {"uci": pv[0].uci(), "san": sans[0], "pv": sans, "cp": cp, "mate": mate,
            "text": format_score(cp, mate), "depth": info.get("depth", 0)}


class _Worker(QObject):
    failed = Signal(str)
    options: dict[str, Any] = {}

    def __init__(self, path: str | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._path = path
        self._cond = threading.Condition()
        self._job: _Job | None = None
        self._generation = 0
        self._search: chess.engine.SimpleAnalysisResult | None = None
        self._closing = False
        self._engine: chess.engine.SimpleEngine | None = None
        self._thread = threading.Thread(target=self._loop, name=type(self).__name__, daemon=True)
        self._thread.start()

    # Called from the GUI thread

    def _submit(self, token: int, **data: Any) -> None:
        with self._cond:
            self._generation += 1
            self._job = _Job(token, self._generation, data)
            self._interrupt()
            self._cond.notify()

    def stop(self) -> None:
        """Drop the current request and stop searching."""
        with self._cond:
            self._generation += 1
            self._job = None
            self._interrupt()

    def close(self) -> None:
        """Stop and end the engine process. Safe to call twice."""
        with self._cond:
            self._closing = True
            self._generation += 1
            self._job = None
            self._interrupt()
            self._cond.notify()
        self._thread.join(timeout=5)

    def _interrupt(self) -> None:
        if self._search is not None:
            try:
                self._search.stop()
            except chess.engine.EngineError:  # it just died; the worker thread deals with that
                pass

    # Called from the worker thread

    def _live(self, job: _Job) -> bool:
        return job.generation == self._generation and not self._closing

    def _loop(self) -> None:
        try:
            while True:
                with self._cond:
                    while self._job is None and not self._closing:
                        self._cond.wait()
                    if self._closing:
                        return
                    job, self._job = self._job, None
                self._attempt(job)
        finally:
            self._drop_engine()

    def _attempt(self, job: _Job) -> None:
        for last in (False, True):
            try:
                if self._engine is None:
                    self._engine = chess.engine.SimpleEngine.popen_uci(self._path or find_engine())
                    self._engine.configure(self.options)
                if self._live(job):
                    self._execute(job)
                return
            except (chess.engine.EngineError, OSError, TimeoutError) as exc:
                self._drop_engine()
                if not self._live(job):
                    return
                if last or isinstance(exc, FileNotFoundError):
                    self.failed.emit(str(exc) or "Stockfish stopped working")
                    return

    def _drop_engine(self) -> None:
        engine, self._engine = self._engine, None
        if engine is not None:
            try:
                engine.close()
            except Exception:  # the process may already be gone
                pass

    def _start(self, job: _Job, board: chess.Board, limit: chess.engine.Limit, **kw: Any) -> chess.engine.SimpleAnalysisResult:
        search = self._engine.analysis(board, limit, **kw)
        with self._cond:
            self._search = search
            if not self._live(job):
                search.stop()
        return search

    def _finish(self) -> None:
        with self._cond:
            self._search = None

    def _execute(self, job: _Job) -> None:
        raise NotImplementedError


class Analyser(_Worker):
    """Best lines for the position on the board, updated as the search deepens."""
    updated = Signal(int, object, int)
    finished = Signal(int)
    options = {"Threads": max(1, min(6, CPUS - 2)), "Hash": 256}

    def analyse(self, token: int, board: chess.Board, multipv: int = 3, seconds: float = 20.0, depth: int = 30) -> None:
        self._submit(token, board=board.copy(), multipv=multipv, limit=chess.engine.Limit(time=seconds, depth=depth))

    def _execute(self, job: _Job) -> None:
        board = job.data["board"]
        want = min(job.data["multipv"], board.legal_moves.count())
        if not want:
            self.finished.emit(job.token)
            return
        search = self._start(job, board, job.data["limit"], multipv=want)
        pending, sent = None, 0.0
        try:
            for _ in search:
                infos = [i for i in search.multipv if i.get("pv") and "score" in i]
                if len(infos) < want or len({i.get("depth") for i in infos}) > 1:
                    continue
                pending = infos
                if time.monotonic() - sent >= 0.1 and self._live(job):
                    self._send(job, board, pending)
                    pending, sent = None, time.monotonic()
        finally:
            self._finish()
        if self._live(job):
            if pending:
                self._send(job, board, pending)
            self.finished.emit(job.token)

    def _send(self, job: _Job, board: chess.Board, infos: list) -> None:
        lines = [_line(board, i) for i in infos]
        self.updated.emit(job.token, lines, lines[0]["depth"])


class Opponent(_Worker):
    """Chooses Stockfish's moves, at an adjustable strength."""
    move_ready = Signal(int, str)
    options = {"Threads": 2, "Hash": 128}

    def think(self, token: int, board: chess.Board, elo: int | None, seconds: float = 0.8) -> None:
        self._submit(token, board=board.copy(), elo=elo, seconds=seconds)

    def _execute(self, job: _Job) -> None:
        board, elo = job.data["board"], job.data["elo"]
        if not any(board.legal_moves):
            return
        strength = {"UCI_LimitStrength": elo is not None}
        if elo is not None:
            strength["UCI_Elo"] = max(1320, min(3190, elo))
        search = self._start(job, board, chess.engine.Limit(time=job.data["seconds"]), options=strength)
        try:
            best = search.wait()
        finally:
            self._finish()
        if self._live(job) and best.move:
            self.move_ready.emit(job.token, best.move.uci())


class Reviewer(_Worker):
    """Evaluates every position of a game in order."""
    evaluated = Signal(int, int, object)
    done = Signal(int)
    options = {"Threads": max(1, min(6, CPUS - 2)), "Hash": 256}

    def review(self, token: int, boards: list[chess.Board], depth: int = 18) -> None:
        self._submit(token, boards=boards, limit=chess.engine.Limit(depth=depth, time=3))

    def _execute(self, job: _Job) -> None:
        for ply, board in enumerate(job.data["boards"]):
            if not self._live(job):
                return
            if any(board.legal_moves):
                search = self._start(job, board, job.data["limit"])
                try:
                    search.wait()
                finally:
                    self._finish()
                if not self._live(job):
                    return
                info = search.info
                if not info.get("pv") or "score" not in info:
                    continue
                line = _line(board, info)
            else:
                cp = (-1000 if board.turn else 1000) if board.is_check() else 0
                line = {"uci": "", "san": "", "pv": [], "cp": cp, "mate": None, "text": "", "depth": 99}
            self.evaluated.emit(job.token, ply, line)
        self.done.emit(job.token)
