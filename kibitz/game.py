"""Chess game state and PGN. Pure Python, no Qt."""
from __future__ import annotations

import io
import re

import chess
import chess.pgn

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}

MAX_PLIES = 1200  # longer than any real game; keeps a hostile file from freezing the app

_PROBLEMS = [
    (chess.STATUS_EMPTY_BOARD, "The board is empty"),
    (chess.STATUS_MISSING_KING, "Each side needs a king"),
    (chess.STATUS_TOO_MANY_KINGS, "Each side can have only one king"),
    (chess.STATUS_PAWNS_ON_BACKRANK, "Pawns can't stand on the first or last rank"),
    (chess.STATUS_TOO_MUCH_MATERIAL, "One side has more pieces than a game allows"),
    (chess.STATUS_OPPOSITE_CHECK, "The side that just moved is still in check"),
    (chess.STATUS_INVALID_CASTLING_RIGHTS, "Castling rights don't match the kings and rooks"),
    (chess.STATUS_INVALID_EP_SQUARE, "The en passant square is not possible"),
    (chess.STATUS_IMPOSSIBLE_CHECK, "That check could not happen in a game"),
]


def parse_fen(fen: str) -> chess.Board:
    """Board for a FEN. Raises ValueError, in plain words, for impossible positions."""
    try:
        board = chess.Board(fen.strip())
    except ValueError as exc:
        raise ValueError("Not a valid FEN") from exc
    if board.fullmove_number > 9999 or board.halfmove_clock > 9999:
        raise ValueError("The move counters are too large")
    status = board.status()
    if status != chess.STATUS_VALID:
        raise ValueError(next((text for flag, text in _PROBLEMS if status & flag), "Not a legal position"))
    return board


class Game:
    """A start position, a list of moves and a cursor (ply, 0..len)."""

    def __init__(self, fen: str | None = None) -> None:
        self._start = parse_fen(fen) if fen else chess.Board()
        self.start_fen = self._start.fen()
        self.moves: list[chess.Move] = []
        self.ply = 0
        self.source: chess.pgn.Game | None = None  # the opened PGN, with its names and comments
        self.more_games = False

    def board_at(self, ply: int) -> chess.Board:
        """A new board after `ply` moves, with its move history."""
        board = self._start.copy()
        for move in self.moves[:ply]:
            board.push(move)
        return board

    @property
    def board(self) -> chess.Board:
        return self.board_at(self.ply)

    def boards(self) -> list[chess.Board]:
        """Every position from the start to the last move."""
        board = self._start.copy()
        out = [board.copy()]
        for move in self.moves:
            board.push(move)
            out.append(board.copy())
        return out

    def fens(self) -> list[str]:
        """FEN of every position from the start to the last move."""
        board = self._start.copy()
        out = [board.fen()]
        for move in self.moves:
            board.push(move)
            out.append(board.fen())
        return out

    def turn_at(self, ply: int) -> chess.Color:
        return self._start.turn if ply % 2 == 0 else not self._start.turn

    def legal_targets(self, square: str) -> list[str]:
        origin = chess.parse_square(square)
        return sorted({chess.square_name(m.to_square) for m in self.board.legal_moves if m.from_square == origin})

    def needs_promotion(self, frm: str, to: str) -> bool:
        a, b = chess.parse_square(frm), chess.parse_square(to)
        return any(m.promotion and m.from_square == a and m.to_square == b for m in self.board.legal_moves)

    def play(self, uci: str) -> str:
        """Play at the cursor, dropping later moves. Returns the SAN."""
        board = self.board
        try:
            move = chess.Move.from_uci(uci)
        except ValueError as exc:
            raise ValueError(f"Bad move: {uci}") from exc
        if move not in board.legal_moves:
            raise ValueError(f"Illegal move: {uci}")
        san = board.san(move)
        self.moves[self.ply:] = [move]
        self.ply += 1
        return san

    def back(self, n: int = 1) -> None:
        self.go_to(self.ply - n)

    def forward(self, n: int = 1) -> None:
        self.go_to(self.ply + n)

    def go_to(self, ply: int) -> None:
        self.ply = max(0, min(len(self.moves), ply))

    def san_list(self) -> list[str]:
        board = self._start.copy()
        return [board.san_and_push(move) for move in self.moves]

    def result(self) -> tuple[str, str] | None:
        return result_of(self.board)

    def captured(self) -> dict:
        """Piece letters each side has taken, and the material lead from White's view."""
        taken: dict[chess.Color, list[int]] = {chess.WHITE: [], chess.BLACK: []}
        board = self._start.copy()
        for move in self.moves[:self.ply]:
            if board.is_en_passant(move):
                taken[board.turn].append(chess.PAWN)
            elif board.is_capture(move):
                taken[board.turn].append(board.piece_type_at(move.to_square))
            board.push(move)
        lead = sum(VALUES[p.piece_type] * (1 if p.color else -1) for p in board.piece_map().values())
        letters = {c: [chess.piece_symbol(t) for t in sorted(ts, key=lambda t: (VALUES[t], t))] for c, ts in taken.items()}
        return {"white": letters[chess.WHITE], "black": letters[chess.BLACK], "advantage": lead}

    def to_pgn(self, headers: dict | None = None) -> str:
        """The whole game as PGN, whatever the cursor.

        An opened game keeps its own names, comments and side lines. Moves changed
        since then become the main line. `headers` are for games started here.
        """
        end = self.board_at(len(self.moves))
        outcome = result_of(end)
        if self.source is None:
            game = chess.pgn.Game.from_board(end)
            game.headers["Result"] = outcome[0] if outcome else "*"
            game.headers.update(headers or {})
            return str(game) + "\n"
        if list(self.source.mainline_moves()) != self.moves:
            node: chess.pgn.GameNode = self.source
            for move in self.moves:
                if node.has_variation(move):
                    node.promote_to_main(move)
                    node = node.variation(move)
                else:
                    node = node.add_main_variation(move)
            self.source.headers["Result"] = outcome[0] if outcome else "*"
        return str(self.source) + "\n"

    @classmethod
    def from_pgn(cls, text: str) -> Game:
        """Main line of the first game in the text, with the cursor at the last move."""
        stream = io.StringIO(text.lstrip("\ufeff \n\r\t"))
        parsed = chess.pgn.read_game(stream)
        if parsed is None or (not parsed.variations and not re.search(r'^\s*\[FEN\s+"', text, re.M)):
            raise ValueError("No chess game found")
        if parsed.errors:
            raise ValueError("The game has a move that isn't legal")
        if parsed.headers.get("Variant", "Standard").lower() not in ("standard", "chess", "from position"):
            raise ValueError("Only standard chess games can be opened")
        game = cls(parsed.headers.get("FEN"))
        game.moves = list(parsed.mainline_moves())
        if len(game.moves) > MAX_PLIES:
            raise ValueError("The game is too long")
        game.source = parsed
        following = chess.pgn.read_headers(stream)
        game.more_games = following is not None and len(following) > 0
        game.ply = len(game.moves)
        return game


def result_of(board: chess.Board) -> tuple[str, str] | None:
    """(score, reason) when the game is over. The board needs its move history."""
    if board.is_checkmate():
        return ("0-1" if board.turn else "1-0", "Checkmate")
    if board.is_stalemate():
        return ("1/2-1/2", "Stalemate")
    if board.is_insufficient_material():
        return ("1/2-1/2", "Not enough pieces to win")
    if board.is_repetition(3):
        return ("1/2-1/2", "Threefold repetition")
    if board.is_fifty_moves():
        return ("1/2-1/2", "Fifty-move rule")
    return None
