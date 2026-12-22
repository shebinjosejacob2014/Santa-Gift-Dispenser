"""Gift dispenser servos on RDK X5 hardware PWM (sysfs), port of the Arduino sketch."""
import os
import threading
import time

from santa.servo_math import angle_to_duty_ns, sweep

PERIOD_NS = 20_000_000  # 50 Hz


class PwmChannel:
    """One sysfs PWM output: /sys/class/pwm/pwmchip<chip>/pwm<channel>."""

    def __init__(self, chip: int, channel: int, root: str = "/sys/class/pwm",
                 access=os.access, sleep=time.sleep):
        self.access, self._sleep = access, sleep
        self.chip_dir = os.path.join(root, f"pwmchip{chip}")
        self.dir = os.path.join(self.chip_dir, f"pwm{channel}")
        self.channel = channel
        self.enabled = False

    def _w(self, name, value):
        with open(os.path.join(self.dir, name), "w") as f:
            f.write(str(value))

    def enable(self):
        if not os.path.isdir(self.dir):
            with open(os.path.join(self.chip_dir, "export"), "w") as f:
                f.write(str(self.channel))
        period = os.path.join(self.dir, "period")
        for _ in range(100):  # udev fixes permissions shortly after export
            if os.path.exists(period) and self.access(period, os.W_OK):
                break
            self._sleep(0.02)
        self._w("period", PERIOD_NS)
        self._w("enable", 1)
        self.enabled = True

    def set_duty_ns(self, ns: int):
        self._w("duty_cycle", int(ns))

    def disable(self):
        try:
            self._w("enable", 0)
        finally:
            self.enabled = False


class MockChannel:
    """Records duties; used by tests and --mock-servos."""

    _t = 0

    def __init__(self):
        self.duties, self.log_t, self.enabled = [], [], False

    def enable(self):
        self.enabled = True

    def set_duty_ns(self, ns):
        MockChannel._t += 1
        self.duties.append(int(ns))
        self.log_t.append(MockChannel._t)

    def disable(self):
        self.enabled = False


class _Aborted(Exception):
    pass


class Dispenser:
    def __init__(self, arm1, arm2, cfg: dict, sleep=time.sleep, clock=None):
        self.arm1, self.arm2, self.cfg, self.sleep = arm1, arm2, cfg, sleep
        self.clock = clock or (time.monotonic if sleep is time.sleep else None)
        self._abort = threading.Event()
        self.pos = {}  # last commanded angle per channel
        self._motion = threading.Lock()  # held while a sequence runs; close() waits for it
        self.arm1.enable()
        self.arm2.enable()

    def _set(self, ch, angle):
        self.pos[id(ch)] = angle
        ch.set_duty_ns(angle_to_duty_ns(angle, self.cfg["min_us"], self.cfg["max_us"]))

    def _check(self):
        if self._abort.is_set():
            raise _Aborted()

    def _move(self, ch, start, end):
        steps = sweep(start, end, self.cfg["step_deg"])
        step_s = self.cfg["step_ms"] / 1000
        if self.clock is None:  # simple step timing (tests with a fake sleep)
            for a in steps:
                self._check()
                self._set(ch, a)
                self.sleep(step_s)
            return
        # clock-driven: each step goes where the arm should be *now*, so a busy CPU makes the motion
        # coarser but never slower (keeps the arms in time with the Jingle Bells music)
        duration = len(steps) * step_s
        t0 = self.clock()
        while True:
            self._check()
            frac = min((self.clock() - t0) / duration, 1.0) if duration > 0 else 1.0
            self._set(ch, steps[min(int(frac * (len(steps) - 1) + 0.5), len(steps) - 1)])
            if frac >= 1.0:
                return
            self.sleep(step_s)

    def _pause(self, ms=None):
        total = (self.cfg["pause_ms"] if ms is None else ms) / 1000
        if self.clock is not None:  # wall-clock hold: stays the same length on a busy CPU
            end = self.clock() + total
            while self.clock() < end:
                self._check()
                self.sleep(min(0.05, max(end - self.clock(), 0)))
            return
        left = total
        while left > 1e-9:  # in small chunks so a stop interrupts long holds
            self._check()
            chunk = min(left, 0.05)
            self.sleep(chunk)
            left -= chunk

    def _run(self, seq):
        with self._motion:
            try:
                seq()
            except _Aborted:
                pass

    def rest(self):
        """Sweep each arm home from where it is (an instant full-range jump can stall a loaded arm)."""
        for ch, home in ((self.arm1, self.cfg["arm1_rest"]), (self.arm2, self.cfg["arm2_rest"])):
            here = self.pos.get(id(ch))
            if here is None or here == home:
                self._set(ch, home)
                continue
            for a in sweep(int(here), home, self.cfg["step_deg"]):
                self._set(ch, a)
                self.sleep(self.cfg["step_ms"] / 1000)
            self._set(ch, home)

    def fake_out(self):
        """Arm 2 creeps halfway out, hesitates, and pulls back."""
        self._run(self._fake_out)

    def _fake_out(self):
        self._move(self.arm2, 0, self.cfg["fakeout_deg"])
        self._pause(self.cfg["fakeout_hold_ms"])
        self._move(self.arm2, self.cfg["fakeout_deg"], 0)

    def dispense(self):
        self._run(self._dispense)

    def _dispense(self):
        """Arduino sequence: arm2 0->arm2_out->0, then arm1 180->arm1_out (hold arm1_hold_ms) ->180."""
        self._move(self.arm2, 0, self.cfg["arm2_out"])  # arm 2 extends only to 160 degrees
        self._pause()
        self._move(self.arm2, self.cfg["arm2_out"], 0)
        self._pause()
        out = self.cfg["arm1_out"]  # arm 1 extends only to 20 degrees, not the full 0
        self._move(self.arm1, 180, out)
        self._pause(self.cfg["arm1_hold_ms"])  # arm 1 holds out so the gift can drop
        self._move(self.arm1, out, 180)

    def close(self, settle_s: float = 1.2):
        """Stop any running sequence, return both arms to rest, and hold the signal long enough for a
        full 180-degree swing before cutting it (otherwise an arm can be left out)."""
        self._abort.set()
        got = self._motion.acquire(timeout=2.0)  # wait for the sequence thread to stop moving
        try:
            try:
                self.rest()
            except BaseException:  # interrupted mid-sweep (e.g. second Ctrl-C): command home directly
                self._set(self.arm1, self.cfg["arm1_rest"])
                self._set(self.arm2, self.cfg["arm2_rest"])
                raise
            self.sleep(settle_s)
        finally:
            if got:
                self._motion.release()
            self.arm1.disable()
            self.arm2.disable()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def make_dispenser(cfg: dict, mock: bool = False) -> Dispenser:
    if mock:
        return Dispenser(MockChannel(), MockChannel(), cfg, sleep=lambda s: time.sleep(s))
    a1 = PwmChannel(cfg["arm1_pwm"]["chip"], cfg["arm1_pwm"]["channel"])
    a2 = PwmChannel(cfg["arm2_pwm"]["chip"], cfg["arm2_pwm"]["channel"])
    return Dispenser(a1, a2, cfg)
