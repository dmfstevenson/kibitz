import chess
import pytest

from kibitz.game import Game


def play(game, *moves):
    for m in moves:
        game.play(m)
    return game


def test_illegal_move_changes_nothing():
    g = play(Game(), "e2e4")
    for bad in ("e2e4", "zz", "e7e4"):
        with pytest.raises(ValueError):
            g.play(bad)
    assert (g.ply, len(g.moves)) == (1, 1)


def test_cursor_clamps_and_new_move_drops_the_rest():
    g = play(Game(), "e2e4", "e7e5", "g1f3")
    g.back(9); assert g.ply == 0
    g.forward(9); assert g.ply == 3
    g.go_to(-4); assert g.ply == 0
    g.go_to(1); g.play("c7c5")
    assert g.san_list() == ["e4", "c5"]


def test_targets_are_square_names():
    assert Game().legal_targets("g1") == ["f3", "h3"]
    assert Game().legal_targets("e7") == []


def test_promotion_choices():
    g = Game("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    assert g.needs_promotion("a7", "a8") and not g.needs_promotion("a1", "a2")
    assert g.play("a7a8n") == "a8=N"
    assert g.captured()["advantage"] == 3


def test_castling_and_en_passant():
    assert play(Game(), "e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "e1g1").san_list()[-1] == "O-O"
    g = play(Game(), "e2e4", "a7a6", "e4e5", "d7d5", "e5d6")
    assert g.captured() == {"white": ["p"], "black": [], "advantage": 1}


def test_knight_on_the_en_passant_square_is_not_a_capture():
    g = play(Game(), "g1f3", "a7a6", "f3e5", "h7h6", "e5c4", "d7d5", "c4d6")
    assert g.captured()["white"] == []


def test_captured_after_back():
    g = play(Game(), "e2e4", "d7d5", "e4d5", "d8d5")
    assert g.captured() == {"white": ["p"], "black": ["p"], "advantage": 0}
    g.back(); assert g.captured()["advantage"] == 1


def test_endings():
    assert play(Game(), "f2f3", "e7e5", "g2g4", "d8h4").result() == ("0-1", "Checkmate")
    assert Game("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1").result()[1] == "Stalemate"
    assert Game("7k/8/6K1/8/8/8/8/8 b - - 0 1").result()[1] == "Not enough pieces to win"
    assert Game("7k/8/6K1/8/8/8/8/R7 w - - 100 90").result()[1] == "Fifty-move rule"
    assert Game().result() is None


def test_threefold_counts_the_start_and_last_position():
    g = Game()
    for i in range(2):
        assert g.result() is None
        play(g, "g1f3", "g8f6", "f3g1", "f6g8")
    assert g.result()[1] == "Threefold repetition"
    g.back(); assert g.result() is None


@pytest.mark.parametrize("fen", [
    "garbage", "8/8/8/8/8/8/8/8 w - - 0 1", "k7/8/8/8/8/8/8/KK6 w - - 0 1",
    "4k3/8/8/8/8/8/4R3/4K3 w - - 0 1", "P3k3/8/8/8/8/8/8/4K3 w - - 0 1", "4k3/8/8/8/8/8/8/4K3 w KQ - 0 1", "4k3/8/8/8/8/8/4P3/4K3 w - - 0 99999999999"])
def test_bad_positions(fen):
    with pytest.raises(ValueError):
        Game(fen)


def test_pgn_round_trip_with_custom_start():
    g = play(Game("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"), "e2e4", "e8e7")
    again = Game.from_pgn(g.to_pgn({"White": "You"}))
    assert (again.start_fen, again.moves, again.ply) == (g.start_fen, g.moves, 2)
    assert '[Result "0-1"]' in play(Game(), "f2f3", "e7e5", "g2g4", "d8h4").to_pgn()


def test_pgn_like_the_big_sites_export():
    text = '''[Event "Rated blitz game"]
[Result "1-0"]
[Variant "Standard"]

1. e4 { [%eval 0.18] [%clk 0:03:00] } 1... e5?! { Inaccuracy. } (1... c5 2. Nf3) 2. Nf3 { [%clk 0:02:58] } 2... Nc6 1-0
'''
    assert Game.from_pgn(text).san_list() == ["e4", "e5", "Nf3", "Nc6"]


@pytest.mark.parametrize("text", ["", "hello there", "see note [1] for details", "1. e4 e5 2. Ke4"])
def test_bad_pgn(text):
    with pytest.raises(ValueError):
        Game.from_pgn(text)


OPENED = """[Event "Club"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]

1. e4 { Best by test } 1... e5 (1... c5 2. Nf3) 2. Nf3 1-0
"""


def test_an_opened_game_keeps_names_comments_and_side_lines():
    g = Game.from_pgn(OPENED)
    same = g.to_pgn({"White": "You"})
    assert 'White "Alice"' in same and "Best by test" in same and "c5" in same and '[Result "1-0"]' in same
    g.go_to(1)
    play(g, "c7c5", "b1c3")
    text = g.to_pgn()
    assert Game.from_pgn(text).san_list() == ["e4", "c5", "Nc3"] == Game.from_pgn(g.to_pgn()).san_list()
    assert "Best by test" in text and "e5" in text and '[Result "*"]' in text


def test_several_games_and_endless_games():
    assert Game.from_pgn(OPENED + "\n" + OPENED).more_games and not Game.from_pgn(OPENED).more_games
    with pytest.raises(ValueError, match="too long"):
        Game.from_pgn(" ".join(["Nf3 Nf6 Ng1 Ng8"] * 400))


def test_fens_match_boards():
    g = play(Game(), "e2e4", "e7e5")
    assert g.fens() == [b.fen() for b in g.boards()]
