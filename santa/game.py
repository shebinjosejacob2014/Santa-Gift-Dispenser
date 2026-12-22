"""Santa v2 state machine: kids get gifts, grown-ups play Santa. Pure logic; time/vision/actions injected."""
import random
import time as _time
from collections import Counter
from dataclasses import dataclass
from enum import Enum

from santa.games import BEATS, THROWS, rps_result, santa_throw
from santa.hands import classify, rps_throw, vote
from santa.vision.age import nudge


class State(Enum):
    IDLE = "idle"
    WAKE = "wake"
    SCAN = "scan"
    KID_GIFT = "kid_gift"
    ROAST = "roast"
    RPS_COUNT = "rps_count"
    RPS_READ = "rps_read"
    RPS_REVEAL = "rps_reveal"
    FAKEOUT = "fakeout"
    DISPENSE = "dispense"
    BYE = "bye"
    COOLDOWN = "cooldown"


@dataclass
class View:
    state: State
    caption: str


WAKE_S = 1.5
REARM_CLEAR_S = 1.5
MIN_SERVO_S = 1.0
LEAVE_STATES = {State.WAKE, State.SCAN, State.ROAST, State.RPS_COUNT, State.RPS_READ, State.RPS_REVEAL,
}


def time_of_day(now: float) -> str:
    h = _time.localtime(now).tm_hour
    return "morning" if 5 <= h < 12 else "afternoon" if h < 17 else "evening" if h < 21 else "night"


class Game:
    def __init__(self, cfg: dict, speech, actions, rng=None, frame_h: int = 480):
        self.g, self.age_cfg = cfg["game"], cfg["age"]
        self.speech, self.actions = speech, actions
        self.rng = rng or random.Random()
        self.frame_h = frame_h
        self.state, self.t0, self.now = State.IDLE, 0.0, 0.0
        self.caption = ""
        self.close_since, self.last_seen, self.armed, self.clear_since = None, 0.0, True, None
        self.last_beckon = -1e9
        self.day, self.visitors_today, self.gifts_today, self.streak = None, 0, 0, 0
        self.people = []
        self.hands = None
        self._new_session()

    # ---------- helpers ----------
    def _new_session(self):
        self.ages, self.objects = None, Counter()
        self.ties = self.misses = 0
        self.labels = []
        self.santa_choice = self.call = self.last_side = None
        self.outcomes = {}
        self.result = None
        self.age_rerequested = False
        self.rounds_played = 0  # finished rounds (a tie counts); the last allowed round is always won

    def _ctx(self, **extra):
        ctx = dict(time_of_day=time_of_day(self.now), gifts_today=self.gifts_today,
                   visitors_today=self.visitors_today, streak=self.streak)
        ctx.update(extra)
        return ctx

    def _line(self, symbol, **extra):
        return self.speech.say(symbol, **self._ctx(**extra))

    def _say(self, symbol, **extra):
        text = self._line(symbol, **extra)
        self.caption = text
        self.actions.say(text)
        return text

    def _enter(self, state):
        self.state, self.t0 = state, self.now
        fn = getattr(self, "_enter_" + state.value, None)
        if fn:
            fn()

    @property
    def elapsed(self):
        return self.now - self.t0

    def _speech_done(self, min_s=0.5):
        return self.elapsed >= min_s and (not self.actions.voice_busy or self.elapsed >= self.g["speech_max_s"])

    def _close(self, people):
        return [p for p in people if p.height_frac(self.frame_h) >= self.g["wake_face_frac"]]

    def _player(self):
        return max(self.people, key=lambda p: p.box[3] - p.box[1]) if self.people else None  # biggest face

    def _player_label(self, rps=False):
        """The playing hand's shape. An RDK-named gesture wins; otherwise the raised (highest) hand,
        so the other hand resting at the player's side is ignored."""
        p = self._player()
        all_hands = self.hands if self.hands is not None else (p.hands if p else [])
        if p is None and not all_hands:
            return None
        if rps:
            hands = [h for h in all_hands if h.kps is not None or h.gesture]
            if not hands:
                return None
            playing = min(hands, key=lambda h: (h.box[1] + h.box[3]) / 2)  # the raised hand plays
            return rps_throw(playing.kps, playing.gesture)
        labelled = [(h, classify(h.kps, h.gesture)) for h in all_hands]
        labelled = [(h, l) for h, l in labelled if l]
        named = [l for h, l in labelled if h.gesture]
        if named:
            return named[0]
        if not labelled:
            return None
        return min(labelled, key=lambda hl: (hl[0].box[1] + hl[0].box[3]) / 2)[1]

    # ---------- entries ----------
    def _enter_idle(self):
        self._new_session()
        self.close_since = None

    def _enter_wake(self):
        self._new_session()
        self.last_seen = self.now
        self.visitors_today += 1
        self.actions.sfx("ding")
        self._say("wake")

    def _enter_scan(self):
        self.actions.sfx("drumroll")
        self.actions.request_ages(self.people)

    def _decide(self):
        valid = [a for a in (self.ages or []) if a is not None]
        kid = (not valid) or any(a < self.g["kid_age"] for a in valid)
        if kid:
            return self._enter(State.KID_GIFT)
        self._enter(State.ROAST)

    def _enter_kid_gift(self):
        n = max(len(self.people), len(self.ages or []))
        self._say("kid_group" if n > 1 else "kid_welcome", n=n)
        self.kid_step = 0

    def _enter_roast(self):
        valid = [a for a in (self.ages or []) if a is not None]
        shown = nudge(sorted(valid)[len(valid) // 2], self.age_cfg["nudge_years"], self.age_cfg["min"])
        obj = next((o for o, _ in self.objects.most_common() if o != "person"), None)
        self._say("roast", age=shown, object=obj, n=len(self.people))

    def _start_game(self):
        self._say("rps_rules")  # the age line already announced rock, paper, scissors
        self._enter(State.RPS_COUNT)

    def _gift_round(self):
        """Everybody gets a present: the player always wins this round (round 2 by default)."""
        return self.rounds_played + 1 >= self.g["win_by_round"]

    def _enter_rps_count(self):
        self.santa_choice = santa_throw(self.rng)
        self.outcomes = {}
        gift = self._gift_round()
        for t in THROWS:  # render every possible reveal while the countdown plays
            santa = BEATS[t] if gift else self.santa_choice  # gift round: Santa "happens" to throw the loser
            res = rps_result(t, santa)
            self.outcomes[t] = (res, self._line("rps_" + res, throw=t, santa_throw=santa))
        self.actions.prepare([text for _, text in self.outcomes.values()])
        self.labels = []
        self.countdown_said = False

    def _enter_rps_read(self):
        self.labels = []

    def _enter_fakeout(self):
        self.streak = 0
        self._say("fakeout")  # "Here comes your gift..." — arm moves only after this line
        self.moved = False

    def _enter_dispense(self):
        self._say("fakeout_turn")  # "Psych! Here it really comes!"
        self.gift_given = False

    def _enter_bye(self):
        sym = {"kid": "bye_kid", "win": "bye_winner"}.get(self.result, "bye_kid")
        self._say(sym)

    def _enter_cooldown(self):
        self.armed, self.clear_since = False, None

    def _resolve(self, result):
        """A win dispenses; a loss goes straight to a rematch, and the rematch is always won."""
        self.result = result
        if result == "win":
            return self._enter(State.FAKEOUT)
        self._rematch()

    def _random_result(self):
        self._say("random_call")  # can't read the hand: fate is kind at Christmas
        self._resolve("win")

    def _rematch(self):
        self.misses, self.ties = 0, 0
        self.result = None
        self._say("rematch")
        self._enter(State.RPS_COUNT)

    # ---------- tick ----------
    def tick(self, now: float, people: list, dets: list, ages, hands=None) -> View:
        """hands: every hand in view (face or not); defaults to the hands attached to people."""
        self.now = now
        self.hands = hands
        day = _time.localtime(now).tm_yday
        if day != self.day:
            self.day, self.visitors_today, self.gifts_today, self.streak = day, 0, 0, 0
        self.people = people
        if people:
            self.last_seen = now
        if self.state in LEAVE_STATES and now - self.last_seen >= self.g["leave_s"]:
            self._enter(State.IDLE)
        else:
            getattr(self, "_tick_" + self.state.value)(people, dets, ages)
        return View(self.state, self.caption)

    def _tick_idle(self, people, dets, ages):
        close = self._close(people)
        if not self.armed:
            if close:
                self.clear_since = None
            elif self.clear_since is None:
                self.clear_since = self.now
            elif self.now - self.clear_since >= REARM_CLEAR_S:
                self.armed = True
        if close and self.armed:
            self.close_since = self.close_since or self.now
            if self.now - self.close_since >= self.g["wake_s"]:
                return self._enter(State.WAKE)
        else:
            self.close_since = None
        if people and not close and self.armed and self.now - self.last_beckon >= self.g["beckon_every_s"]:
            self.last_beckon = self.now
            self._say("beckon")

    def _tick_wake(self, people, dets, ages):
        if self.elapsed >= WAKE_S:
            self._enter(State.SCAN)

    def _tick_scan(self, people, dets, ages):
        if ages is not None and any(a is not None for a in ages):
            self.ages = ages
        elif not self.age_rerequested and self.elapsed > self.g["scan_s"] / 2 and people:
            self.age_rerequested = True
            self.actions.request_ages(people)
        self.objects.update(d.name for d in dets)
        if self.elapsed >= self.g["scan_s"]:
            self._decide()

    def _tick_kid_gift(self, people, dets, ages):
        if self.kid_step == 0 and self._speech_done():
            self.kid_step, self.t0 = 1, self.now
            self._say("dispense_kid")  # "Here comes your present!"
        elif self.kid_step == 1 and self._speech_done(0.3):
            self.kid_step, self.t0 = 2, self.now
            self._give_gift()
        elif self.kid_step == 2 and self.elapsed >= MIN_SERVO_S and not self.actions.servo_busy:
            self.result = "kid"
            self._enter(State.BYE)

    def _give_gift(self):
        """Arms move only after Santa has finished announcing the gift; Jingle Bells plays meanwhile."""
        self.actions.dispense()
        self.actions.sfx("jingle")
        self.gifts_today += 1

    def _tick_roast(self, people, dets, ages):
        if self._speech_done():
            self._start_game()

    def _tick_rps_count(self, people, dets, ages):
        if not self.countdown_said and self._speech_done(0.3):
            self.countdown_said = True
            self.t0 = self.now
            self._say("countdown")
        elif self.countdown_said and self._speech_done(1.0):
            self._enter(State.RPS_READ)

    def _tick_rps_read(self, people, dets, ages):
        self.labels.append(self._player_label(rps=True))
        seen = [l for l in self.labels if l in THROWS]  # blank frames don't count against a flickering throw
        if self.elapsed < self.g["read_s"]:
            return
        throw = vote(seen, need=0.5) if len(seen) >= 6 else None
        if throw is None and self.elapsed < self.g["max_read_s"]:
            return
        if throw is None:
            self.misses += 1
            if self.misses >= 2:
                return self._random_result()
            self._say("show_hand")
            return self._enter(State.RPS_COUNT)
        res, text = self.outcomes[throw]
        self.caption = text
        self.actions.say(text)
        self.result = res
        self._enter(State.RPS_REVEAL)

    def _tick_rps_reveal(self, people, dets, ages):
        if not self._speech_done(0.5):
            return
        self.rounds_played += 1
        if self.result != "tie":
            return self._resolve(self.result)
        self.ties += 1
        self._enter(State.RPS_COUNT)  # the tie line already says so; the next round is the gift round

    def _tick_fakeout(self, people, dets, ages):
        if not self.moved and self._speech_done(0.3):
            self.moved, self.t0 = True, self.now
            self.actions.fake_out()
        elif self.moved and self.elapsed >= MIN_SERVO_S and not self.actions.servo_busy:
            self._enter(State.DISPENSE)

    def _tick_dispense(self, people, dets, ages):
        if not self.gift_given and self._speech_done(0.3):
            self.gift_given, self.t0 = True, self.now
            self._give_gift()
        elif self.gift_given and self.elapsed >= MIN_SERVO_S and not self.actions.servo_busy:
            self._enter(State.BYE)

    def _tick_bye(self, people, dets, ages):
        if self._speech_done(1.0):
            self._enter(State.COOLDOWN)

    def _tick_cooldown(self, people, dets, ages):
        if self.elapsed >= self.g["cooldown_s"]:
            self._enter(State.IDLE)
