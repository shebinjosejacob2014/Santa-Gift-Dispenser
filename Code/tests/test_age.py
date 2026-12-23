import numpy as np

from santa.vision.age import AgeWorker, bracket, nudge, vote


def test_nudge():
    assert nudge(30) == 25
    assert nudge(6) == 3
    assert nudge(40, years=5, floor=3) == 35


def test_bracket():
    assert bracket(5) == "child" and bracket(12) == "child"
    assert bracket(13) == "teen" and bracket(19) == "teen"
    assert bracket(20) == "young_adult" and bracket(34) == "young_adult"
    assert bracket(35) == "adult" and bracket(59) == "adult"
    assert bracket(60) == "elder"


def test_vote():
    assert vote([]) is None
    assert vote([20, 30, 90]) == 30


class Boom:
    def estimate(self, crop):
        raise RuntimeError("model blew up")


class Fixed:
    def estimate(self, crop):
        return 28.0


def test_worker_failure_gives_none():
    w = AgeWorker(estimator_factory=Boom)
    try:
        w.submit([np.zeros((50, 50, 3), np.uint8)])
        assert w.result(timeout=5) == [None]
    finally:
        w.close()


def test_worker_returns_ages():
    w = AgeWorker(estimator_factory=Fixed)
    try:
        w.submit([np.zeros((50, 50, 3), np.uint8)] * 2)
        assert w.result(timeout=5) == [28.0, 28.0]
    finally:
        w.close()


def test_worker_timeout_gives_nones():
    w = AgeWorker(estimator_factory=Fixed)
    try:
        assert w.result(timeout=0.05) is None  # nothing submitted
    finally:
        w.close()
