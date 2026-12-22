import random
import re

import pytest

from santa.speech import GRAMMAR_PATH, Speech

CTX = dict(age=34, n=3, object="cell phone", throw="rock", santa_throw="paper", call="heads", side="tails",
           time_of_day="evening", gifts_today=4, streak=2, visitors_today=12)
TOP = ["beckon", "wake", "roast", "kid_welcome", "kid_group", "dispense_kid", "rps_rules", "countdown",
       "rps_win", "rps_lose", "rps_tie", "show_hand", "random_call", "fakeout", "fakeout_turn", "rematch",
       "bye_kid", "bye_winner"]
KID = ["kid_welcome", "kid_group", "dispense_kid", "bye_kid"]
BANNED = ["fat", "ugly", "old-looking", "wrinkl", "bald", "weight", "skinny", "short", "stupid", "dumb", "idiot", "hate"]
TEASE = ["lose", "lost", "no gift", "naughty", "nope"]
GRUMPY = ["grumpy", "curses", "put it down", "for nothing", "don't get", "no gift this time", "afraid", "too late", "go away"]


def sp(seed=0, path=GRAMMAR_PATH):
    return Speech(path, rng=random.Random(seed))


def test_every_top_symbol_expands_fully():
    s = sp()
    for sym in TOP:
        for _ in range(30):
            line = s.say(sym, **CTX)
            assert line and "#" not in line and "{" not in line, (sym, line)


def test_nested_and_slots(tmp_path):
    g = tmp_path / "g.yaml"
    g.write_text('top: ["#hi# {name}!"]\nhi: ["Hello"]\n')
    assert Speech(str(g), rng=random.Random(0)).say("top", name="Rudolph") == "Hello Rudolph!"


def test_need_and_tags_filtering(tmp_path):
    g = tmp_path / "g.yaml"
    g.write_text('top:\n  - "Plain"\n  - {t: "Phone {object}", need: [object]}\n  - {t: "Night owl", tags: [night]}\n')
    s = Speech(str(g), rng=random.Random(0))
    outs = {s.say("top") for _ in range(30)}
    assert outs == {"Plain"}
    outs = {s.say("top", object="cup", time_of_day="night") for _ in range(60)}
    assert {"Phone cup", "Night owl"} <= outs


def test_no_line_twice_in_a_row():
    s = sp(1)
    for sym in ["roast", "kid_welcome", "rps_win", "rps_lose", "wake"]:
        lines = [s.say(sym, **CTX) for _ in range(30)]
        assert all(a != b for a, b in zip(lines, lines[1:])), (sym, lines)


def test_lines_are_short():
    s = sp(9)
    for sym in TOP:
        for _ in range(40):
            line = s.say(sym, **CTX)
            assert len(line.split()) <= 10, (sym, line)


def test_no_banned_words_in_samples():
    s = sp(2)
    for sym in TOP:
        for _ in range(150):
            line = s.say(sym, **CTX).lower()
            for w in BANNED:
                pat = r"\b" + re.escape(w) + (r"\w*" if w == "wrinkl" else r"\b")
                assert not re.search(pat, line), (sym, w, line)


def test_kid_lines_never_tease():
    s = sp(3)
    for sym in KID:
        for _ in range(200):
            line = s.say(sym, **CTX).lower()
            for w in TEASE:
                assert not re.search(r"\b" + re.escape(w) + r"\b", line), (sym, w, line)


def test_unknown_symbol_raises():
    with pytest.raises(KeyError):
        sp().say("nope_not_here")


def test_never_grumpy():
    s = sp(4)
    for sym in TOP:
        for _ in range(150):
            line = s.say(sym, **CTX).lower()
            for w in GRUMPY:
                assert w not in line, (sym, w, line)


def test_rps_rules_do_not_explain_the_game():
    s = sp(5)
    for _ in range(100):
        line = s.say("rps_rules", **CTX).lower()
        for w in ("fist", "palm", "flat hand", "two fingers", "open hand"):
            assert w not in line, line


def test_hand_instructions_say_away_from_face_not_close_to_camera():
    s = sp(8)
    for sym in ("closer", "show_hand", "rps_rules"):
        for _ in range(60):
            line = s.say(sym, **CTX).lower()
            assert "close to the camera" not in line and "closer" not in line and "a step closer" not in line, line
            assert "next to your face" not in line and "beside your face" not in line, line


def test_countdown_always_says_when_to_throw():
    s = sp(10)
    for _ in range(20):
        assert s.say("countdown", **CTX) == "Rock... [0.75s] paper... [0.75s] scissors... [0.75s] GO!"
