"""Openings to practise. Pure Python, no Qt.

An opening has main lines, a setup, or both. Lines are full games in SAN; while the
game follows one, the other side plays its moves too. A setup lists where the
player's pieces go, in the usual order, whatever the other side does.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache, cached_property
from pathlib import Path

import chess

from .opening_notes import NOTES


@dataclass(frozen=True)
class Opening:
    name: str
    colour: chess.Color
    setup: str = ""               # piece letter, from, to: "g2g3 Bf1g2 Ke1g1"
    lines: tuple[str, ...] = ()
    setup_after: str = ""         # a move that has to be on the board before the setup makes sense

    @cached_property
    def _book(self) -> dict[str, list[str]]:
        """Next moves for every position in the lines, so a different move order still counts."""
        book: dict[str, list[str]] = {}
        for line in self.lines:
            board = chess.Board()
            for san in line.split():
                moves = book.setdefault(board.epd(), [])
                uci = board.push_san(san).uci()
                if uci not in moves:
                    moves.append(uci)
        return book

    def book_moves(self, board: chess.Board) -> list[str]:
        return self._book.get(board.epd(), [])

    def setup_moves(self, board: chess.Board) -> list[str]:
        """Setup moves still to play that are legal now, in the usual order."""
        if board.turn != self.colour or (self.setup_after and self.setup_after not in map(str, board.move_stack)):
            return []
        out = []
        for item in self.setup.split():
            uci = item[-4:]
            move = chess.Move.from_uci(uci)
            piece = chess.Piece(chess.Piece.from_symbol(item[:-4] or "P").piece_type, self.colour)
            if board.piece_at(move.from_square) == piece and board.is_legal(move):
                out.append(uci)
        return out

    def in_order(self, board: chess.Board, moves: list[str]) -> list[str]:
        """Leave out setup moves that would shut in an earlier one, such as e3 before Bf4."""
        def blocks(uci: str, earlier: str) -> bool:
            after = board.copy(stack=False)
            after.push_uci(uci)
            after.turn = self.colour
            return not after.is_legal(chess.Move.from_uci(earlier))
        return [uci for i, uci in enumerate(moves) if not any(blocks(uci, earlier) for earlier in moves[:i])]

    def knows(self, uci: str) -> bool:
        """Whether the player makes this move somewhere in the opening."""
        return uci in self._own or any(item[-4:] == uci for item in self.setup.split())

    @cached_property
    def _own(self) -> set[str]:
        return {u for epd, moves in self._book.items() if (epd.split()[1] == "w") == self.colour for u in moves}

    def reason(self, board: chess.Board, uci: str) -> str:
        """Why the opening plays this move, or "" if it doesn't."""
        booked = uci in self.book_moves(board)
        if not booked and uci not in self.setup_moves(board):
            return ""
        notes, san, before = NOTES[self.name, self.colour], _key(board, chess.Move.from_uci(uci)), ""
        if booked and board.move_stack:
            last = board.peek()
            before = _key(_before(board), last)
        return notes.get(f"{before} {san}") or notes.get(san) or notes.get(san.replace("x", ""), "")


def _before(board: chess.Board) -> chess.Board:
    board = board.copy()
    board.pop()
    return board


def _key(board: chess.Board, move: chess.Move) -> str:
    """SAN without check marks or disambiguation."""
    return re.sub(r"^([NBRQ])[a-h]?[1-8]?(x?[a-h][1-8])$", r"\1\2", board.san(move).rstrip("+#"))


@cache
def _named() -> dict[str, str]:
    text = (Path(__file__).resolve().parent / "assets" / "openings.tsv").read_text(encoding="utf-8")
    return dict(line.split("\t") for line in text.splitlines())


def position_name(board: chess.Board) -> str:
    """The opening this exact position belongs to, or "" if it has no name. The table is lichess-org/chess-openings."""
    return _named().get(board.epd(), "")


# The lines come from https://github.com/lichess-org/chess-openings (CC0) and published main lines.
# In each, the player has one move per position, while the other side may have several to choose from.
OPENINGS = [
    Opening("Italian Game", chess.WHITE, "d2d3 c2c3 Ke1g1 Rf1e1 Nb1d2 h2h3 Nd2f1 Nf1g3", (
        "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O Re1 a6 Bb3 Ba7 h3",
        "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 a6",
        "e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Be7",
        "e4 e5 Nf3 Nc6 Bc4 Nf6 d3 h6 O-O d6"), setup_after="f1c4"),
    Opening("Ruy Lopez", chess.WHITE, lines=(
        # Chigorin, Breyer, Zaitsev, Marshall, Open, Berlin
        "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Na5 Bc2 c5 d4 Qc7 Nbd2 Bd7 Nf1 Rfe8 Ne3 g6",
        "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Nb8 d4 Nbd7 Nbd2 Bb7 Bc2 c5",
        "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Bb7 d4 Re8 Nbd2 Bf8 a3 h6",
        "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 O-O c3 d5 exd5 Nxd5 Nxe5 Nxe5 Rxe5 c6 d4 Bd6 Re1 Qh4 "
        "g3 Qh3 Be3 Bg4",
        "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Nxe4 d4 b5 Bb3 d5 dxe5 Be6 c3 Nc5",
        "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6 Bxc6 dxc6 dxe5 Nf5 Qxd8+ Kxd8 Nc3 Bd7")),
    Opening("London System", chess.WHITE, "d2d4 Bc1f4 e2e3 Ng1f3 c2c3 Nb1d2 Bf1d3 h2h3 Ke1g1", (
        "d4 d5 Bf4 Nf6 e3 c5 c3 Nc6 Nd2 Bf5 Ngf3 e6",
        "d4 d5 Bf4 Nf6 e3 g6 Nf3 Bg7 Bd3 O-O Nbd2 c5 c3 Nc6",
        "d4 Nf6 Bf4 e6 e3 d5 Nf3 Bd6 Nbd2 O-O c3 c5 Bd3 Nc6 Bg3 b6",
        "d4 Nf6 Bf4 g6 e3 Bg7 Nf3 d6 Be2 O-O")),
    Opening("Queen's Gambit", chess.WHITE, lines=(
        # Declined: Orthodox, Tartakower, Lasker. Accepted. Slav. Semi-Slav
        "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7 Rc1 c6 Bd3 dxc4 Bxc4 Nd5 Bxe7 Qxe7 O-O Nxc3 Rxc3 e5 "
        "dxe5 Nxe5 Nxe5 Qxe5",
        "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 b6 cxd5 Nxd5 Bxe7 Qxe7 Nxd5 exd5 Rc1 Be6",
        "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 Ne4 Bxe7 Qxe7 cxd5 Nxc3 bxc3 exd5 Qb3 Rd8 c4 Be6",
        "d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5 O-O a6 Qe2 b5 Bb3 Bb7 Rd1 Nbd7 Nc3 Bd6",
        "d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5 O-O a6 Qe2 b5 Bb3 Nc6 Rd1 c4 Bc2 Nb4 Nc3 Nxc2 Qxc2 Bb7 d5 Qc7",
        "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6 Bxc4 Bb4 O-O O-O Qe2",
        "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 e3 Nbd7 Bd3 dxc4 Bxc4 b5 Bd3 a6 e4 c5 e5 cxd4 Nxb5 Nxe5 Nxe5 axb5 O-O Qd5 "
        "Qe2 Ba6 Bg5")),
    Opening("Caro-Kann", chess.BLACK, "d7d5 Bc8f5 e7e6 Ng8f6 Nb8d7 Bf8e7 Ke8g8", (
        # Classical (two orders), Advance (Short, van der Wiel), Exchange, Panov, Two Knights
        "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6 h4 h6 Nf3 Nd7 h5 Bh7 Bd3 Bxd3 Qxd3 e6 Bd2 Ngf6 O-O-O Be7",
        "e4 c6 d4 d5 Nd2 dxe4 Nxe4",
        "e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2 c5 Be3",
        "e4 c6 d4 d5 e5 Bf5 Nc3 e6 g4 Bg6 Nge2 c5 h4",
        "e4 c6 d4 d5 exd5 cxd5 Bd3 Nc6 c3 Nf6 Bf4 Bg4 Qb3",
        "e4 c6 d4 d5 exd5 cxd5 c4 Nf6 Nc3 e6 Nf3 Be7 cxd5 Nxd5 Bd3 Nc6 O-O O-O Re1",
        "e4 c6 Nc3 d5 Nf3 Bg4 h3 Bxf3 Qxf3 e6")),
    Opening("Sicilian Defence", chess.BLACK, lines=(
        # Najdorf: main line, English Attack, Opocensky. Moscow. Alapin. Closed
        "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Bg5 e6 f4 Be7 Qf3 Qc7 O-O-O Nbd7 g4 b5 Bxf6 Nxf6 g5 Nd7 f5 Bxg5+",
        "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 f3 Be7 Qd2 O-O O-O-O Nbd7 g4 b5 g5 b4",
        "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be2 e5 Nb3 Be7 O-O O-O",
        "e4 c5 Nf3 d6 Bb5+ Bd7 Bxd7+ Qxd7 O-O Nc6 c3 Nf6",
        "e4 c5 c3 Nf6 e5 Nd5 Nf3 Nc6 Bc4 Nb6 Bb3 c4 Bc2 Qc7 Qe2",
        "e4 c5 Nc3 Nc6 g3 g6 Bg2 Bg7 d3 d6 f4 e5 Nh3 Nge7")),
    Opening("Queen's Gambit Declined", chess.BLACK, lines=(
        # Orthodox: main line, Rubinstein Attack. Exchange. Harrwitz Attack
        "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7 Rc1 c6 Bd3 dxc4 Bxc4 Nd5 Bxe7 Qxe7 O-O Nxc3 Rxc3 e5 "
        "dxe5 Nxe5 Nxe5 Qxe5",
        "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7 Rc1 c6 Qc2 a6 cxd5 exd5 Bd3",
        "d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 c6 e3 Be7 Bd3 Nbd7 Nge2 O-O O-O Re8 Qc2 Nf8",
        "d4 d5 c4 e6 Nc3 Nf6 Nf3 Be7 Bf4 O-O e3 c5 dxc5 Bxc5 Qc2 Nc6 a3 Qa5 O-O-O",
        "d4 d5 c4 e6 Nc3 Nf6 Nf3 Be7 Bf4 O-O e3 c5 dxc5 Bxc5 Qc2 Nc6 Rd1 Qa5 a3")),
    Opening("Hippo", chess.WHITE, "g2g3 Bf1g2 d2d3 e2e3 Ng1e2 b2b3 Bc1b2 Nb1d2 a2a3 h2h3 Ke1g1"),
    Opening("Hippo", chess.BLACK, "g7g6 Bf8g7 d7d6 e7e6 Ng8e7 b7b6 Bc8b7 Nb8d7 a7a6 h7h6 Ke8g8"),
    # King's Indian Attack
    Opening("King's Indian", chess.WHITE, "Ng1f3 g2g3 Bf1g2 Ke1g1 d2d3 Nb1d2 e2e4 Rf1e1 h2h3", (
        "Nf3 d5 g3 c5 Bg2 Nf6 O-O e6 d3 Nc6 Nbd2 Be7 e4 O-O Re1",
        "Nf3 d5 g3 g6 Bg2 Bg7 O-O e5 d3 Ne7",
        "Nf3 d5 g3 c6 Bg2 Bg4 O-O Nd7",
        "Nf3 Nf6 g3 d5 Bg2 c6 O-O Bf5 d3 e6 Nbd2",
        "Nf3 Nf6 g3 d5 Bg2 e6 O-O Be7")),
    # King's Indian Defence: Classical (Traditional, Bayonet), Saemisch, Fianchetto, Four Pawns
    Opening("King's Indian", chess.BLACK, "Ng8f6 g7g6 Bf8g7 d7d6 Ke8g8 e7e5 Nb8d7 c7c6 Rf8e8 h7h6", (
        "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7 Ne1 Nd7 Be3 f5 f3 f4 Bf2 g5 Rc1 Ng6",
        "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7 b4 Nh5 Re1 f5 Ng5 Nf6 Bf3 c6",
        "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O Be3 Nc6 Nge2 a6 Qd2 Rb8",
        "d4 Nf6 c4 g6 Nf3 Bg7 g3 O-O Bg2 d6 O-O Nbd7 Nc3 e5 e4 c6 h3",
        "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f4 O-O Nf3 c5 d5 e6 Be2 exd5")),
]


def names(colour: str) -> list[str]:
    """Openings for "white" or "black", or for "random" those that both can play."""
    white, black = ([o.name for o in OPENINGS if o.colour == c] for c in chess.COLORS)
    return white if colour == "white" else black if colour == "black" else [n for n in white if n in black]


def find(name: str, colour: chess.Color) -> Opening | None:
    return next((o for o in OPENINGS if (o.name, o.colour) == (name, colour)), None)
