#!/usr/bin/env python3
"""Play one grown-up visit end to end with the real voice and servos, no camera:
round 1 the pretend player loses, round 2 they win, Santa dispenses to Jingle Bells.
python3 tools/demo_round.py [--mock-servos]"""
import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from santa.config import load_config  # noqa: E402
from santa.game import Game, State  # noqa: E402
from santa.games import BEATS  # noqa: E402
from santa.main import Actions  # noqa: E402
from santa.servos import make_dispenser  # noqa: E402
from santa.speech import Speech  # noqa: E402
from santa.vision.types import Hand, Person  # noqa: E402
from santa.voice import Voice  # noqa: E402
from tests.test_hands import NONE, hand  # noqa: E402  (a fist's 21 points)

TICK = 0.05


def throw_hand(t):
    if t == "paper":
        return Hand(box=(120, 120, 170, 170), gesture="Palm")
    if t == "scissors":
        return Hand(box=(120, 120, 170, 170), gesture="Victory")
    return Hand(box=(120, 120, 170, 170), kps=hand(NONE))  # rock


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock-servos", action="store_true")
    a = ap.parse_args()
    os.chdir(ROOT)
    cfg = load_config(os.path.join(ROOT, "config.yaml"))
    voice = Voice(cfg["voice"]["model"], cfg["voice"]["cache_dir"])
    voice.warmup()
    time.sleep(8)  # let the voice engine load before Santa speaks
    with make_dispenser(cfg["servo"], mock=a.mock_servos) as d:
        d.rest()
        actions = Actions(voice, d, age_worker=None)
        game = Game(cfg, Speech(), actions, frame_h=cfg["camera"]["height"])
        game.armed = True
        last = None
        end = time.time() + 120
        while time.time() < end:
            st = game.state
            hands = []
            if st in (State.RPS_COUNT, State.RPS_READ):
                # round 1: throw the hand that loses to Santa's; round 2 Santa lets you win anyway
                t = BEATS[game.santa_choice] if game.rounds_played == 0 else "rock"
                hands = [throw_hand(t)]
            p = Person(box=(250, 40, 390, 290), score=1.0, head=(280, 50, 360, 150), hands=hands)
            ages = [40.0] if st == State.SCAN else None
            game.tick(time.time(), [p], [], ages)
            if game.state != last:
                print(f"[demo] state={game.state.value}", flush=True)
                last = game.state
            if game.state == State.COOLDOWN:
                break
            time.sleep(TICK)
        while voice.busy:
            time.sleep(0.1)
        print(f"[demo] done: rounds={game.rounds_played} gifts={game.gifts_today}", flush=True)


if __name__ == "__main__":
    main()
