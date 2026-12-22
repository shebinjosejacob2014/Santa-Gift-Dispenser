import random

from santa.config import load_config
from santa.game import Game, State
from santa.speech import Speech
from santa.vision.types import Hand, Person
from tests.test_hands import ALL, NONE, hand

CFG = load_config("/nonexistent")
DT = 0.05


class Actions:
    def __init__(self):
        self.said, self.sfx_played, self.prepared = [], [], []
        self.age_requests = self.fakeouts = self.dispenses = 0
        self.servo_busy = self.voice_busy = False

    def say(self, text):
        self.said.append(text)

    def sfx(self, name):
        self.sfx_played.append(name)

    def prepare(self, texts):
        self.prepared.extend(texts)

    def request_ages(self, people):
        self.age_requests += 1

    def fake_out(self):
        self.fakeouts += 1

    def dispense(self):
        self.dispenses += 1


def gesture_hand(label):
    if label == "paper":
        return Hand(box=(0, 0, 1, 1), kps=hand(ALL), gesture="Palm")
    if label == "scissors":
        return Hand(box=(0, 0, 1, 1), kps=None, gesture="Victory")
    if label == "thumbs_up":
        return Hand(box=(0, 0, 1, 1), kps=None, gesture="ThumbUp")
    if label == "thumbs_down":
        return Hand(box=(0, 0, 1, 1), kps=hand(dict(thumb=True), thumb="down"))
    if label == "rock":
        return Hand(box=(0, 0, 1, 1), kps=hand(NONE))
    return Hand(box=(0, 0, 1, 1))


def person(frac=0.5, label=None, x=50):
    hands = [gesture_hand(label)] if label else []
    return Person(box=(x, 10, x + 100, 10 + frac * 480), score=1.0, head=(x + 30, 15, x + 70, 60), hands=hands)


class Sim:
    def __init__(self, seed=0, game_choice=None):
        self.a = Actions()
        self.rng = random.Random(seed)
        self.g = Game(CFG, Speech(rng=random.Random(seed)), self.a, rng=self.rng, frame_h=480)
        self.t = 1_000_000.0
        self.views = []

    def run(self, seconds, people=(), dets=(), ages=None, until=None):
        for _ in range(int(round(seconds / DT))):
            ppl = people() if callable(people) else list(people)
            v = self.g.tick(self.t, ppl, list(dets), ages)
            self.views.append(v)
            self.t += DT
            if until is not None and v.state == until:
                return v
        return self.views[-1]

    def until(self, state, max_s=30, **kw):
        v = self.run(max_s, until=state, **kw)
        assert v.state == state, f"stuck in {v.state}, wanted {state}"
        return v


def adult_to_game(s, game="rps"):
    if isinstance(s.a, TimedActions):
        s.g.actions = s.a
    s.until(State.SCAN, 3, people=[person()])
    s.until(State.RPS_COUNT, 30, people=[person()], ages=[40.0])


# ---------- kids ----------
def test_kid_gets_gift_without_game_or_fakeout():
    s = Sim()
    s.until(State.SCAN, 3, people=[person()])
    s.until(State.BYE, 30, people=[person()], ages=[7.0])
    assert s.a.dispenses == 1 and s.a.fakeouts == 0
    assert not any(st == State.RPS_COUNT for st in (v.state for v in s.views))
    s.until(State.IDLE, 20, people=[person()])


def test_unknown_age_counts_as_kid():
    s = Sim()
    s.until(State.SCAN, 3, people=[person()])
    s.until(State.BYE, 30, people=[person()], ages=None)
    assert s.a.dispenses == 1 and s.a.fakeouts == 0


def test_group_with_kid_gets_gift():
    s = Sim()
    s.until(State.SCAN, 3, people=[person(), person(x=300)])
    s.until(State.BYE, 30, people=[person(), person(x=300)], ages=[42.0, 9.0])
    assert s.a.dispenses == 1


# ---------- rock paper scissors ----------
def play_rps(seed, player):
    s = Sim(seed)
    adult_to_game(s, "rps")
    santa = s.g.santa_choice
    assert santa in ("rock", "paper", "scissors")
    assert len(s.a.prepared) >= 3  # outcome lines rendered ahead of the reveal
    s.run(4, people=[person(label=player)])
    return s, santa


def test_rps_win_gives_gift():
    from santa.games import BEATS
    for seed in range(20):
        s = Sim(seed)
        adult_to_game(s, "rps")
        player = [t for t, beaten in BEATS.items() if beaten == s.g.santa_choice][0]
        s.until(State.BYE, 30, people=[person(label=player)])
        assert s.a.dispenses == 1 and s.a.fakeouts == 1
        return
    raise AssertionError("no seed")


def test_rps_lose_goes_straight_to_rematch_without_tease():
    from santa.games import BEATS
    s = Sim(3)
    adult_to_game(s, "rps")
    s.run(0.1)
    lose_with = BEATS[s.g.santa_choice]
    s.until(State.RPS_REVEAL, 20, people=[person(label=lose_with)])
    s.until(State.RPS_COUNT, 20, people=[person()])  # lost -> rematch countdown, no tease
    assert s.a.fakeouts == 0 and s.a.dispenses == 0
    assert all(st.state.value != "tease" for st in s.views)


def test_rps_second_round_always_wins():
    from santa.games import BEATS
    s = Sim(6)
    adult_to_game(s, "rps")
    # always throw the losing hand: round 1 loses, round 2 is Santa's gift
    s.until(State.BYE, 60, people=lambda: [person(label=BEATS[s.g.santa_choice]) if s.g.santa_choice else person()])
    assert s.a.dispenses == 1 and s.g.rounds_played == 2 and s.a.fakeouts == 1


def test_rps_tie_counts_as_a_round_then_second_round_wins():
    s = Sim(5)
    adult_to_game(s, "rps")
    s.until(State.BYE, 60, people=lambda: [person(label=s.g.santa_choice) if s.g.santa_choice else person()])
    assert s.a.dispenses == 1 and s.g.rounds_played == 2


def test_no_hand_twice_still_gets_a_gift():
    s = Sim(7)
    adult_to_game(s, "rps")
    s.until(State.BYE, 60, people=[person()])  # person visible, never shows a hand
    assert any("closer" in t.lower() or "hand" in t.lower() or "glasses" in t.lower() for t in s.a.said)
    assert s.a.dispenses == 1


def test_leave_during_game_goes_idle_without_gift():
    s = Sim(1)
    adult_to_game(s, "rps")
    s.until(State.IDLE, 5, people=[])
    assert s.a.dispenses == 0


# ---------- general ----------
def test_far_person_does_not_wake_but_is_beckoned():
    s = Sim()
    v = s.run(40, people=[person(frac=0.06)])
    assert v.state == State.IDLE and len(s.a.said) >= 1


def test_same_person_does_not_retrigger():
    s = Sim()
    s.until(State.SCAN, 3, people=[person()])
    s.until(State.IDLE, 60, people=[person()], ages=[8.0])
    v = s.run(5, people=[person()])
    assert v.state == State.IDLE and s.a.dispenses == 1
    s.run(2, people=[])
    v = s.run(3, people=[person()])
    assert v.state != State.IDLE


def test_captions_never_empty_after_wake():
    s = Sim(9)
    s.run(2, people=[])
    s.run(60, people=[person(label="rock")], ages=[40.0])
    woke = False
    for v in s.views:
        woke = woke or v.state == State.WAKE
        if woke and v.state != State.IDLE:
            assert v.caption


class TimedActions(Actions):
    """Voice stays busy for 1 s after each line, like a real speaker."""

    def __init__(self, clock):
        super().__init__()
        self.clock, self.busy_until, self.log = clock, 0.0, []

    @property
    def voice_busy(self):
        return self.clock() < self.busy_until

    @voice_busy.setter
    def voice_busy(self, v):
        pass

    def say(self, text):
        super().say(text)
        self.busy_until = max(self.busy_until, self.clock()) + 1.0
        self.log.append(("say", text, self.clock()))

    def sfx(self, name):
        super().sfx(name)
        self.log.append(("sfx", name, self.clock()))

    def dispense(self):
        super().dispense()
        self.log.append(("dispense", None, self.clock()))


def check_gift_order(s, gift_symbols):
    log = s.a.log
    i = next(k for k, e in enumerate(log) if e[0] == "dispense")
    t_disp = log[i][2]
    before = [e for e in log[:i] if e[0] == "say"]
    assert before, "nothing said before the gift"
    last_say = before[-1]
    assert t_disp >= last_say[2] + 1.0 - 1e-6, "dispensed while Santa was still talking"
    jingles = [e for e in log if e[0] == "sfx" and e[1] == "jingle"]
    assert jingles and abs(jingles[0][2] - t_disp) < 1e-6, "jingle must start with the dispense"


def test_kid_gift_said_then_dispense_with_jingle():
    s = Sim()
    s.a = TimedActions(lambda: s.t)
    s.g.actions = s.a
    s.until(State.SCAN, 3, people=[person()])
    s.until(State.BYE, 40, people=[person()], ages=[7.0])
    check_gift_order(s, ["dispense_kid"])


def test_adult_win_said_then_dispense_with_jingle():
    from santa.games import BEATS
    s = Sim(1)
    s.a = TimedActions(lambda: s.t)
    s.g.actions = s.a
    s.until(State.SCAN, 3, people=[person()])
    s.until(State.RPS_READ, 40, people=[person()], ages=[40.0])
    player = [t for t, beaten in BEATS.items() if beaten == s.g.santa_choice][0]
    s.until(State.BYE, 40, people=[person(label=player)])
    assert s.a.dispenses == 1
    check_gift_order(s, ["fakeout_turn"])


class ServoLog(TimedActions):
    def fake_out(self):
        super().fake_out()
        self.log.append(("fake_out", None, self.clock()))


def assert_servo_after_speech(s):
    for i, e in enumerate(s.a.log):
        if e[0] in ("fake_out", "dispense"):
            says = [x for x in s.a.log[:i] if x[0] == "say"]
            assert says and e[2] >= says[-1][2] + 1.0 - 1e-6, f"{e[0]} moved while Santa was still talking: {says[-1][1]!r}"


def test_win_every_servo_move_waits_for_speech():
    from santa.games import BEATS
    s = Sim(1)
    s.a = ServoLog(lambda: s.t)
    s.g.actions = s.a
    adult_to_game(s, "rps")
    player = [t for t, beaten in BEATS.items() if beaten == s.g.santa_choice][0]
    s.until(State.BYE, 40, people=[person(label=player)])
    assert s.a.dispenses == 1
    assert_servo_after_speech(s)


def test_raised_hand_plays_not_the_resting_hand():
    from santa.games import BEATS
    s = Sim(1)
    adult_to_game(s, "rps")
    player = [t for t, beaten in BEATS.items() if beaten == s.g.santa_choice][0]
    p = person()
    resting = Hand(box=(60, 380, 100, 420), kps=hand(ALL) if player != "paper" else hand(NONE))  # hand at the side
    raised = gesture_hand(player)
    raised.box = (120, 120, 170, 170)  # up near the face
    raised.gesture = None if player == "rock" else raised.gesture
    p.hands = [resting, raised]
    s.until(State.BYE, 40, people=[p])
    assert s.a.dispenses == 1, "Santa read the resting hand instead of the raised one"


def test_raised_fist_beats_resting_open_hand():
    for seed in range(60):
        s = Sim(seed)
        adult_to_game(s, "rps")
        if s.g.santa_choice != "scissors":
            continue  # need a round where rock wins
        p = person()
        resting = Hand(box=(60, 380, 100, 420), kps=hand(ALL))     # relaxed open hand at the side -> paper
        fist = Hand(box=(120, 120, 170, 170), kps=hand(NONE))      # raised fist -> rock (RDK has no name)
        p.hands = [resting, fist]
        s.until(State.BYE, 40, people=[p])
        assert s.a.dispenses == 1 and s.g.rounds_played == 1, "resting open hand was read instead of the raised fist"
        return
    raise AssertionError("no seed with santa scissors")


def test_flickering_victory_still_reads_scissors():
    s = Sim(4)
    adult_to_game(s, "rps")
    k = {"n": 0}

    def flicker():
        k["n"] += 1
        p = person()
        p.hands = [Hand(box=(120, 120, 170, 170), gesture="Victory")] if k["n"] % 3 == 0 else []
        return [p]

    s.until(State.RPS_REVEAL, 10, people=flicker)
    assert s.a.said[-1] == s.g.outcomes["scissors"][1]


def test_raised_fist_beats_resting_hand_named_palm():
    for seed in range(60):
        s = Sim(seed)
        adult_to_game(s, "rps")
        if s.g.santa_choice != "scissors":
            continue
        p = person()
        p.hands = [Hand(box=(60, 380, 100, 420), gesture="Palm"),     # open hand hanging at the side
                   Hand(box=(120, 120, 170, 170), kps=hand(NONE))]   # raised fist
        s.until(State.BYE, 40, people=[p])
        assert s.a.dispenses == 1 and s.g.rounds_played == 1, "resting Palm was read instead of the raised fist"
        return
    raise AssertionError("no seed")


def test_game_reads_hands_even_when_not_attached_to_a_face():
    s = Sim(2)
    adult_to_game(s)
    v = None
    for _ in range(200):
        v = s.g.tick(s.t, [person()], [], None, hands=[Hand(box=(120, 120, 170, 170), gesture="Victory")])
        s.t += DT
        if v.state == State.RPS_REVEAL:
            break
    assert v.state == State.RPS_REVEAL and s.a.said[-1] == s.g.outcomes["scissors"][1]


def test_adults_always_play_rock_paper_scissors():
    for seed in range(15):
        s = Sim(seed)
        adult_to_game(s)
        assert all("coin" not in v.state.value for v in s.views)


def test_santa_says_little_before_the_game():
    s = Sim(2)
    adult_to_game(s)
    s.until(State.RPS_READ, 20, people=[person()])
    # wake, the age + game line, the hand reminder, the countdown: nothing else
    assert len(s.a.said) == 4, s.a.said
    assert all(len(t.split()) <= 10 for t in s.a.said), s.a.said
