import chess
import pytest

from kibitz.openings import OPENINGS, names, position_name

START = {("Italian Game", chess.WHITE): "e2e4 g1f3 f1c4"}
each = pytest.mark.parametrize("opening", OPENINGS, ids=lambda o: f"{o.name} {chess.COLOR_NAMES[o.colour]}")


@each
def test_lines_are_legal_and_explained(opening):
    for line in opening.lines:
        board = chess.Board()
        for san in line.split():
            moves = opening.book_moves(board)
            if board.turn == opening.colour:
                assert len(moves) == 1, board.fen()  # one answer to learn
                assert opening.reason(board, moves[0]), f"{san} at {board.fen()}"
            board.push_san(san)


@each
def test_setup_is_legal_and_explained(opening):
    board, wanted = chess.Board(), {item[-4:] for item in opening.setup.split()}
    for uci in START.get((opening.name, opening.colour), "").split():
        board.turn = opening.colour
        board.push_uci(uci)
    board.turn = opening.colour
    while moves := opening.setup_moves(board):
        assert opening.reason(board, moves[0]), moves[0]
        board.push_uci(moves[0])
        wanted.remove(moves[0])
        board.turn = opening.colour
    assert not wanted


def test_a_setup_move_does_not_shut_in_another():
    london = next(o for o in OPENINGS if o.name == "London System")
    board = chess.Board()
    board.push_san("d4"); board.push_san("a6")
    assert london.in_order(board, ["c1f4", "e2e3", "g1f3"]) == ["c1f4", "g1f3"]


def test_italian_setup_needs_the_italian_bishop():
    italian, board = OPENINGS[0], chess.Board()
    board.push_san("e4"); board.push_san("c5")
    assert italian.setup_moves(board) == []


def test_random_offers_only_what_both_sides_can_play():
    assert names("random") == ["Hippo", "King's Indian"]
    assert len(names("white")) == 6 and len(names("black")) == 5


def test_position_name():
    board = chess.Board()
    for san in "e4 e5 Nf3 Nc6 Bb5".split():
        board.push_san(san)
    assert position_name(board) == "Ruy Lopez" and position_name(chess.Board("4k3/8/8/8/8/8/8/4K3 w - - 0 1")) == ""
