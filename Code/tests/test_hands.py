import numpy as np

from santa.hands import classify, vote

# MediaPipe-style 21 points: 0 wrist; thumb 1-4; index 5-8; middle 9-12; ring 13-16; pinky 17-20.
# Hand upright in image coords (y grows downward), palm facing camera.
BASES = {"thumb": (-40, -30), "index": (-20, -80), "middle": (0, -85), "ring": (20, -80), "pinky": (38, -70)}
IDX = {"thumb": 1, "index": 5, "middle": 9, "ring": 13, "pinky": 17}


def hand(extended, thumb="side"):
    k = np.zeros((21, 2), np.float32)
    k[0] = (100, 200)
    for f, (bx, by) in BASES.items():
        i = IDX[f]
        base = np.array([100 + bx, 200 + by * 0.5])
        if f == "thumb":
            d = {"side": np.array([-1.0, -0.4]), "up": np.array([0.0, -1.0]), "down": np.array([0.0, 1.0])}[thumb]
            if not extended.get("thumb"):
                d = np.array([0.6, -0.3])  # tucked across palm
        else:
            d = np.array([0.0, -1.0]) if extended.get(f) else np.array([0.0, 0.25])
        for j in range(4):
            reach = (j + 1) * 18 if (extended.get(f) or f == "thumb") else (j + 1) * 6
            k[i + j] = base + d * reach
        if f != "thumb" and not extended.get(f):
            k[i + 3] = k[0] + (k[i] - k[0]) * 0.8  # tip curled back toward wrist
    return k


ALL = dict(thumb=True, index=True, middle=True, ring=True, pinky=True)
NONE = {}


def test_rdk_names_map_directly():
    k = hand(NONE)
    assert classify(k, "Palm") == "paper"
    assert classify(k, "Victory") == "scissors"
    assert classify(k, "ThumbUp") == "thumbs_up"


def test_open_palm_from_points():
    assert classify(hand(ALL), None) == "paper"


def test_scissors_from_points():
    assert classify(hand(dict(index=True, middle=True)), None) == "scissors"


def test_fist_is_rock():
    assert classify(hand(NONE), None) == "rock"


def test_thumbs_up_and_down():
    up = hand(dict(thumb=True), thumb="up")
    up[0] = (100, 200)
    assert classify(up, None) == "thumbs_up"
    down = hand(dict(thumb=True), thumb="down")
    assert classify(down, None) == "thumbs_down"


def test_ambiguous_is_none():
    assert classify(hand(dict(index=True, ring=True, pinky=True)), None) is None
    assert classify(None, None) is None


def test_vote():
    assert vote(["rock"] * 6 + ["paper"] * 2 + [None] * 2) == "rock"
    assert vote(["rock", "paper", None, None, None]) is None   # not enough agreement
    assert vote([]) is None


# Real frame from the board (2026-11-27): a clear thumbs-up the RDK did not name, previously read as rock.
THUMB_UP_REAL = [[316.1, 271.8], [329.6, 237.9], [339.2, 198.7], [354.5, 172.6], [360.3, 141.3], [364.1, 198.7],
                 [398.7, 203.9], [389.1, 206.5], [377.6, 209.1], [373.8, 219.6], [402.6, 222.2], [393.0, 224.8],
                 [383.4, 227.4], [375.7, 240.5], [402.6, 235.2], [393.0, 240.5], [383.4, 245.7], [379.5, 261.3],
                 [400.7, 253.5], [393.0, 258.7], [383.4, 261.3]]


def test_real_unnamed_thumbs_up():
    assert classify(np.array(THUMB_UP_REAL, np.float32), None) == "thumbs_up"


def test_fist_with_thumb_at_side_stays_rock():
    k = hand(NONE)
    k[1:5] = [[95, 185], [88, 178], [84, 172], [82, 168]]  # thumb resting along the side, pointing sideways-up a bit
    k[4] = [70, 170]
    assert classify(k, None) == "rock"


# Real fist from the labelled recording (2026-11-27) that the finger rule could not decide.
FIST_UNSURE_REAL = [[514.7, 288.7], [525.1, 256.1], [544.2, 231.1], [573.7, 213.8], [601.5, 211.9], [532.1, 204.2],
                    [570.2, 202.3], [580.6, 206.1], [598.0, 211.9], [532.1, 217.6], [573.7, 213.8], [582.4, 215.7],
                    [599.7, 217.6], [537.3, 233.0], [573.7, 229.2], [580.6, 231.1], [589.3, 231.1], [539.0, 254.1],
                    [570.2, 248.4], [573.7, 250.3], [582.4, 246.5]]


def test_rps_throw_trusts_rdk_names_and_defaults_to_rock():
    from santa.hands import rps_throw
    assert rps_throw(np.array(FIST_UNSURE_REAL, np.float32), None) == "rock"
    assert rps_throw(hand(NONE), "ThumbUp") is None            # a thumbs-up is not a throw
    assert rps_throw(hand(NONE), "Palm") == "paper"
    assert rps_throw(None, "Victory") == "scissors"
    assert rps_throw(hand(ALL), None) == "paper"              # clearly open hand the RDK didn't name
    assert rps_throw(None, None) is None                      # no hand data at all


def test_thumbs_are_not_rps_throws():
    from santa.hands import rps_throw
    assert rps_throw(np.array(THUMB_UP_REAL, np.float32), None) is None
    for name in ("ThumbUp", "ThumbLeft", "ThumbRight", "Okay", "Awesome", "Mute"):
        assert rps_throw(hand(NONE), name) is None, name
    assert rps_throw(hand(dict(thumb=True), thumb="down"), None) is None
