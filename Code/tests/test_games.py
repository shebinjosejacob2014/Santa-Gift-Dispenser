import random

from santa.games import THROWS, rps_result, santa_throw


def test_rps_table():
    assert rps_result("rock", "scissors") == "win"
    assert rps_result("scissors", "paper") == "win"
    assert rps_result("paper", "rock") == "win"
    assert rps_result("scissors", "rock") == "lose"
    assert rps_result("rock", "paper") == "lose"
    assert rps_result("paper", "scissors") == "lose"
    for t in THROWS:
        assert rps_result(t, t) == "tie"


def test_santa_throw_is_fair():
    rng = random.Random(0)
    counts = {t: 0 for t in THROWS}
    for _ in range(3000):
        counts[santa_throw(rng)] += 1
    assert all(900 < c < 1100 for c in counts.values())

