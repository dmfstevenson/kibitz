import os
import signal
import subprocess

import chess
import pytest

from kibitz import engine


def children():
    out = subprocess.run(["pgrep", "-P", str(os.getpid()), "-f", "stockfish"], capture_output=True, text=True)
    return {int(p) for p in out.stdout.split()}


@pytest.fixture
def make(pump):
    made = []

    def build(cls, *args):
        made.append(cls(*args))
        return made[-1]
    yield build
    for w in made:
        w.close()
        w.close()
    assert pump(lambda: not children(), 3)


def collect(signal_):
    got = []
    signal_.connect(lambda *a: got.append(a))
    return got


def test_three_sorted_lines(make, pump):
    w = make(engine.Analyser); ups, ends = collect(w.updated), collect(w.finished)
    w.analyse(7, chess.Board(), depth=12)
    assert pump(lambda: ends)
    token, lines, depth = ups[-1]
    assert (token, depth, len(lines)) == (7, 12, 3)
    assert [l["cp"] for l in lines] == sorted((l["cp"] for l in lines), reverse=True)
    assert lines[0]["pv"][0] == lines[0]["san"]


def test_scores_are_from_whites_side(make, pump):
    w = make(engine.Analyser); ups, ends = collect(w.updated), collect(w.finished)
    w.analyse(1, chess.Board("3qk3/8/8/8/8/8/8/4K3 b - - 0 1"), depth=10)
    assert pump(lambda: ends)
    best = ups[-1][1][0]
    assert (best["mate"] or best["cp"]) < 0 and best["text"].startswith("-")


def test_mate_and_single_legal_move(make, pump):
    w = make(engine.Analyser); ups, ends = collect(w.updated), collect(w.finished)
    w.analyse(1, chess.Board("6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1"), depth=8)
    assert pump(lambda: len(ends) == 1) and ups[-1][1][0]["text"] == "M1"
    w.analyse(2, chess.Board("k7/8/1K6/8/8/8/8/7R b - - 0 1"), depth=6)
    assert pump(lambda: len(ends) == 2) and len(ups[-1][1]) == 1


def test_only_the_last_request_counts(make, pump):
    w = make(engine.Analyser); ups, ends = collect(w.updated), collect(w.finished)
    for i in range(30):
        w.analyse(i, chess.Board(), depth=40 if i < 29 else 10)
    assert pump(lambda: ends)
    assert ends == [(29,)] and ups[-1][0] == 29


def test_stop_silences(make, pump):
    w = make(engine.Analyser); ups = collect(w.updated)
    w.analyse(1, chess.Board(), depth=60)
    assert pump(lambda: ups)
    w.stop(); pump(seconds=0.2); n = len(ups); pump(seconds=0.5)
    assert len(ups) == n


def test_opponent_strengths_and_cancel(make, pump):
    w = make(engine.Opponent); got = collect(w.move_ready)
    for token, elo in ((1, 1320), (2, None)):
        w.think(token, chess.Board(), elo, 0.1)
        assert pump(lambda: len(got) == token)
        assert chess.Move.from_uci(got[-1][1]) in chess.Board().legal_moves
    w.think(3, chess.Board(), None, 0.5); w.stop()
    pump(seconds=0.8)
    assert len(got) == 2


def test_review_in_order_to_checkmate(make, pump):
    w = make(engine.Reviewer); got, done = collect(w.evaluated), collect(w.done)
    b = chess.Board(); boards = [b.copy()]
    for m in ("f2f3", "e7e5", "g2g4", "d8h4"):
        b.push_uci(m); boards.append(b.copy())
    w.review(5, boards, 10)
    assert pump(lambda: done)
    assert [g[1] for g in got] == [0, 1, 2, 3, 4]
    assert got[3][2]["mate"] == -1 and got[4][2]["cp"] == -1000


def test_recovers_from_a_crash(make, pump):
    w = make(engine.Analyser); ups, ends, bad = collect(w.updated), collect(w.finished), collect(w.failed)
    w.analyse(1, chess.Board(), depth=60)
    assert pump(lambda: ups)
    for pid in children():
        os.kill(pid, signal.SIGKILL)
    w.analyse(2, chess.Board(), depth=8)
    assert pump(lambda: (2,) in ends) and not bad


def test_missing_engine(make, pump, monkeypatch, tmp_path):
    monkeypatch.setenv("KIBITZ_ENGINE", "/bin/true")
    assert engine.find_engine() == "/bin/true"
    w = make(engine.Analyser, str(tmp_path / "none")); bad = collect(w.failed)
    w.analyse(1, chess.Board())
    assert pump(lambda: bad)
