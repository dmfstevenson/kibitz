import pytest

from kibitz.review import format_score, label, win_chance


def test_win_chance_is_symmetric_and_clamped():
    assert win_chance(0, None) == 0
    assert win_chance(150, None) == pytest.approx(-win_chance(-150, None))
    assert win_chance(5000, None) == win_chance(1000, None) < 1
    assert (win_chance(None, 3), win_chance(None, -3)) == (1, -1)


@pytest.mark.parametrize("loss,want", [(0.05, ""), (0.11, "inaccuracy"), (0.21, "mistake"), (0.5, "blunder"), (-0.4, "")])
def test_labels_for_both_sides(loss, want):
    assert label(0.2, 0.2 - loss, True) == want
    assert label(-0.2, -0.2 + loss, False) == want


def test_format_score():
    got = [format_score(*a) for a in [(35, None), (-120, None), (0, None), (None, 3), (None, -2)]]
    assert got == ["+0.35", "-1.20", "0.00", "M3", "-M2"]
