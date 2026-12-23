import pytest

from santa.config import load_config
from santa.servo_math import angle_to_duty_ns
from santa.servos import Dispenser, MockChannel

CFG = load_config("/nonexistent")["servo"]


class Clock:
    def __init__(self):
        self.t = 0.0

    def sleep(self, s):
        self.t += s


def make():
    a1, a2, clk = MockChannel(), MockChannel(), Clock()
    return Dispenser(a1, a2, CFG, sleep=clk.sleep), a1, a2, clk


def test_dispense_order():
    d, a1, a2, _ = make()
    d.rest()
    n1, n2 = len(a1.duties), len(a2.duties)
    d.dispense()
    arm2 = a2.duties[n2:]
    arm1 = a1.duties[n1:]
    peak = arm2.index(angle_to_duty_ns(160))
    assert arm2[0] == 500_000 and arm2[-1] == 500_000 and peak > 0
    assert arm1[0] == 2_500_000 and min(arm1) == angle_to_duty_ns(20) and arm1[-1] == 2_500_000
    # arm2 finishes before arm1 starts moving
    assert a2.log_t[-1] <= a1.log_t[n1 + 1]


def test_dispense_timing():
    d, _, _, clk = make()
    d.dispense()
    expected = 2 * 81 * 0.020 + 2 * 81 * 0.020 + 3.0 + 2 * 0.5
    assert abs(clk.t - expected) <= 4 * 0.020 + 1e-6


def test_fake_out():
    d, a1, a2, _ = make()
    d.rest()
    n1 = len(a1.duties)
    d.fake_out()
    assert max(a2.duties) == 1_500_000 and a2.duties[-1] == 500_000
    assert len(a1.duties) == n1


def test_close_on_exception():
    a1, a2, clk = MockChannel(), MockChannel(), Clock()

    def boom(s):
        clk.sleep(s)
        if clk.t > 1.0:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        with Dispenser(a1, a2, CFG, sleep=boom) as d:
            d.dispense()
    assert a1.duties[-1] == 2_500_000 and a2.duties[-1] == 500_000
    assert not a1.enabled and not a2.enabled


def test_pwm_enable_waits_for_writable(tmp_path):
    from santa.servos import PwmChannel
    chip = tmp_path / "pwmchip0"
    (chip / "pwm0").mkdir(parents=True)
    for n in ("period", "enable", "duty_cycle"):
        (chip / "pwm0" / n).write_text("0")
    calls = {"n": 0}

    def access(path, mode):
        calls["n"] += 1
        return calls["n"] > 3  # writable only after udev catches up

    ch = PwmChannel(0, 0, root=str(tmp_path), access=access, sleep=lambda s: None)
    ch.enable()
    assert calls["n"] > 3 and (chip / "pwm0" / "period").read_text() == "20000000"


def test_close_gives_arms_time_to_reach_rest_before_cutting_power():
    a1, a2, clk = MockChannel(), MockChannel(), Clock()
    events = []
    orig_disable = a1.disable

    def disable():
        events.append(("disable", clk.t))
        orig_disable()

    a1.disable = disable
    d = Dispenser(a1, a2, CFG, sleep=clk.sleep)
    d._set(a1, 0)  # arm 1 left fully extended (e.g. stopped mid-dispense)
    t_before = clk.t
    d.close()
    assert a1.duties[-1] == 2_500_000 and a2.duties[-1] == 500_000
    assert events and events[0][1] - t_before >= 1.0


def test_arm1_holds_extended_3s_before_retracting():
    a1, a2, clk = MockChannel(), MockChannel(), Clock()
    times = []
    orig = a1.set_duty_ns

    def spy(ns):
        times.append((clk.t, ns))
        orig(ns)

    a1.set_duty_ns = spy
    Dispenser(a1, a2, CFG, sleep=clk.sleep).dispense()
    t_out = next(t for t, ns in times if ns == angle_to_duty_ns(20))  # arm 1 out (20 degrees)
    t_back = next(t for t, ns in times if t > t_out and ns > 500_000)
    assert 3.0 <= t_back - t_out < 3.5


def test_arm2_still_pauses_half_a_second():
    a1, a2, clk = MockChannel(), MockChannel(), Clock()
    times = []
    orig = a2.set_duty_ns

    def spy(ns):
        times.append((clk.t, ns))
        orig(ns)

    a2.set_duty_ns = spy
    Dispenser(a1, a2, CFG, sleep=clk.sleep).dispense()
    t_out = next(t for t, ns in times if ns == angle_to_duty_ns(160))
    t_back = next(t for t, ns in times if t > t_out and ns < angle_to_duty_ns(160))
    assert 0.5 <= t_back - t_out < 1.0


def test_close_during_running_dispense_ends_at_rest():
    import threading
    import time as _t

    class Chan(MockChannel):
        at_disable = None

        def disable(self):
            self.at_disable = self.duties[-1] if self.duties else None  # where the arm is when power is cut
            super().disable()

    a1, a2 = Chan(), Chan()
    d = Dispenser(a1, a2, dict(CFG, step_ms=5), sleep=_t.sleep)
    worker = threading.Thread(target=d.dispense, daemon=True)
    worker.start()
    _t.sleep(0.6)            # mid-dispense
    d.close(settle_s=0.3)    # service stopped; the process would exit right after this
    assert a1.at_disable == 2_500_000 and a2.at_disable == 500_000, "an arm was left out after stopping mid-dispense"
    worker.join(timeout=2)
    assert not worker.is_alive(), "dispense kept running after close"


def test_rest_sweeps_gradually_from_where_the_arm_is():
    a1, a2, clk = MockChannel(), MockChannel(), Clock()
    d = Dispenser(a1, a2, CFG, sleep=clk.sleep)
    d.rest()
    d._move(a1, 180, 0)          # arm 1 out
    n = len(a1.duties)
    d.rest()
    back = a1.duties[n:]
    assert back[-1] == 2_500_000
    assert len(back) > 20, "arm 1 jumped back in one step instead of sweeping"
    steps = [abs(b - a) for a, b in zip(back, back[1:])]
    assert max(steps) <= 30_000  # no more than ~2.7 degrees per step


def test_arm1_never_extends_past_20_degrees():
    d, a1, a2, _ = make()
    d.dispense()
    assert min(a1.duties) == angle_to_duty_ns(20)


def test_arm2_extends_only_to_160_degrees():
    d, a1, a2, _ = make()
    d.dispense()
    assert max(a2.duties) == angle_to_duty_ns(160)


def test_moves_keep_their_duration_when_the_cpu_is_busy():
    class SlowClock:
        """Every sleep takes 3x longer than asked, like a busy Python process."""
        def __init__(self):
            self.t = 0.0

        def sleep(self, s):
            self.t += 3 * s

        def now(self):
            return self.t

    c = SlowClock()
    a1, a2 = MockChannel(), MockChannel()
    d = Dispenser(a1, a2, CFG, sleep=c.sleep, clock=c.now)
    d._move(a2, 0, 160)
    nominal = 81 * CFG["step_ms"] / 1000  # 81 steps of 2 degrees
    assert c.t <= nominal + 3 * CFG["step_ms"] / 1000 + 1e-6, f"move took {c.t:.2f}s, nominal {nominal:.2f}s"
    assert a2.duties[-1] == angle_to_duty_ns(160)
