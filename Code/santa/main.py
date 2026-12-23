"""Santa's gift dispenser: RDK faces + hands (ROS 2) -> game -> voice / servos."""
import argparse
import os
import signal
import sys
import threading
import time

from santa.config import load_config
from santa.game import Game
from santa.servos import make_dispenser
from santa.speech import Speech
from santa.voice import Voice

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAPPING = "[santa] Santa's camera is napping... is the santa-vision service running?"
TICK_S = 0.05


class Actions:
    """Bridges the pure game to real voice, servos and the age worker."""

    def __init__(self, voice, dispenser, age_worker):
        self.voice, self.dispenser, self.age_worker = voice, dispenser, age_worker
        self.frame = None
        self._servo = threading.Lock()
        self._servo_busy = False

    @property
    def voice_busy(self):
        return self.voice.busy

    @property
    def servo_busy(self):
        return self._servo_busy

    def say(self, text):
        print(f"[santa] SAY: {text}", flush=True)
        self.voice.say(text)

    def sfx(self, name):
        self.voice.sfx(name)

    def prepare(self, texts):
        self.voice.prepare(texts)

    def request_ages(self, people):
        if self.frame is None:
            return
        crops = []
        H, W = self.frame.shape[:2]
        for p in people:
            hb = p.head_box()
            if hb is None:
                continue
            x1, y1, x2, y2 = hb
            pad = 0.35 * (x2 - x1)
            crop = self.frame[int(max(y1 - pad, 0)):int(min(y2 + pad, H)),
                              int(max(x1 - pad, 0)):int(min(x2 + pad, W))]
            if crop.size:
                crops.append(crop.copy())
        if crops:
            self.age_worker.submit(crops)

    def _servo_job(self, fn):
        if self._servo_busy:
            return
        self._servo_busy = True  # set before the thread starts so the game sees it at once

        def job():
            try:
                with self._servo:
                    fn()
            except Exception as e:
                print(f"[servo] {e}", flush=True)
            finally:
                self._servo_busy = False

        threading.Thread(target=job, daemon=True).start()

    def fake_out(self):
        self._servo_job(self.dispenser.fake_out)

    def dispense(self):
        self._servo_job(self.dispenser.dispense)


def parse(argv):
    ap = argparse.ArgumentParser(description="Santa's gift dispenser")
    ap.add_argument("--config", default=os.path.join(ROOT, "config.yaml"))
    ap.add_argument("--mock-servos", action="store_true")
    ap.add_argument("--no-voice", action="store_true")
    ap.add_argument("--ticks", type=int, default=0, help="stop after N ticks (testing)")
    return ap.parse_args(argv)


def run(argv=None, vision=None, age_worker=None, voice=None) -> int:
    args = parse(argv if argv is not None else sys.argv[1:])
    os.chdir(ROOT)
    cfg = load_config(args.config)
    if vision is None:
        from santa.ros_vision import RosVision
        vision = RosVision()
    if age_worker is None:
        from santa.vision.age import AgeWorker
        age_worker = AgeWorker(cfg["age"]["models_dir"])
    if voice is None:
        voice = Voice(cfg["voice"]["model"], cfg["voice"]["cache_dir"], enabled=not args.no_voice)
    dispenser = make_dispenser(cfg["servo"], mock=args.mock_servos)
    actions = Actions(voice, dispenser, age_worker)
    game = Game(cfg, Speech(), actions, frame_h=cfg["camera"]["height"])

    def on_term(*_):
        raise KeyboardInterrupt

    try:
        signal.signal(signal.SIGTERM, on_term)
    except ValueError:
        pass  # not main thread (tests)

    vision.start()
    dispenser.rest()
    voice.warmup()  # load the voice engine now, not on the first visitor (loading stalls ~5 s)
    from collections import Counter
    diag = Counter()
    t_diag = time.time()
    n, frames, t_log, last_ts, cam_ok, last_state = 0, 0, time.time(), None, True, None
    try:
        while True:
            t_tick = time.time()
            people, frame, ts = vision.latest()
            if frame is not None and ts != last_ts:
                last_ts = ts
                actions.frame = frame
                frames += 1
            if vision.ok != cam_ok:
                cam_ok = vision.ok
                print(NAPPING if not cam_ok else "[santa] camera is back", flush=True)
            ages = age_worker.result()
            if ages is not None:
                print(f"[santa] ages={[None if a is None else round(a) for a in ages]}", flush=True)
            hands = vision.hands() if hasattr(vision, "hands") else None
            view = game.tick(time.time(), people, [], ages, hands=hands)
            if view.state.value == "rps_read":
                hs = hands if hands is not None else [h for p in people for h in p.hands]
                diag[f"faces={len(people)} hands={len(hs)} named={sorted({h.gesture for h in hs if h.gesture})}"] += 1
            vision.status = view.state.value
            if view.state != last_state:
                if last_state is not None and last_state.value == "rps_read":
                    from collections import Counter
                    print(f"[santa] hand reads: {dict(Counter(game.labels))}", flush=True)
                    print(f"[santa] seen while reading: {dict(diag.most_common(5))}", flush=True)
                    diag.clear()
                print(f"[santa] state={view.state.value} people={len(people)}", flush=True)
                last_state = view.state
            n += 1
            took = time.time() - t_tick
            if took > 0.5:
                print(f"[santa] slow tick {took:.1f}s in state={view.state.value}", flush=True)
            if args.ticks and n >= args.ticks:
                break
            if time.time() - t_diag >= 5:
                st = getattr(vision, "stats", None)
                if st is not None:
                    hands_now = sum(len(p.hands) for p in people)
                    print(f"[santa] vision: msgs={st['msgs']} with_hands={st['msgs_with_hands']} "
                          f"lag={st['lag_ms']}ms faces_now={len(people)} hands_now={hands_now}", flush=True)
                    st["msgs"] = st["msgs_with_hands"] = 0
                t_diag = time.time()
            if time.time() - t_log >= 30:
                print(f"[santa] {frames / (time.time() - t_log):.1f} frames/s, state={view.state.value}", flush=True)
                t_log, frames = time.time(), 0
            time.sleep(TICK_S)
    except KeyboardInterrupt:
        pass
    finally:
        for step in (dispenser.close, vision.stop, age_worker.close, voice.close):
            try:
                step()
            except Exception as e:
                print(f"[santa] cleanup: {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(run())
