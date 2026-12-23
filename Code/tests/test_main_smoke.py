import numpy as np

from santa import main
from santa.vision.types import Person


class FakeVision:
    def __init__(self, ok=True, people=()):
        self._ok, self.people = ok, list(people)
        self.started = self.stopped = False

    def start(self):
        self.started = True

    @property
    def ok(self):
        return self._ok

    def latest(self):
        if not self._ok:
            return [], None, 0.0
        return list(self.people), np.zeros((480, 640, 3), np.uint8), 1.0

    def stop(self):
        self.stopped = True


class FakeDetect:
    def __init__(self):
        self.calls = 0

    def infer(self, img):
        self.calls += 1
        return []


class FakeAge:
    def submit(self, crops):
        pass

    def result(self, timeout=0.0):
        return None

    def close(self):
        pass


def run(vision):
    return main.run(["--mock-servos", "--no-voice", "--ticks", "30"], vision=vision, age_worker=FakeAge())


def test_smoke_runs_and_cleans_up():
    v = FakeVision(people=[Person(box=(0, 0, 100, 400), score=1.0)])
    assert run(v) == 0
    assert v.started and v.stopped


def test_vision_lost_is_logged_once(capsys):
    assert run(FakeVision(ok=False)) == 0
    assert capsys.readouterr().out.count("camera is napping") == 1
