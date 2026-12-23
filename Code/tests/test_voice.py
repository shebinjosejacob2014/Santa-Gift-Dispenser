import subprocess
import time

from santa.voice import Voice


class FakeSynth:
    def __init__(self):
        self.calls = []

    def __call__(self, text, path):
        self.calls.append(text)
        open(path, "wb").write(b"RIFF")


def wait_idle(v, t=2.0):
    end = time.time() + t
    while v.busy and time.time() < end:
        time.sleep(0.01)


def test_cache_hit_skips_synth(tmp_path):
    played = []
    synth = FakeSynth()
    v = Voice(cache_dir=str(tmp_path), synth=synth,
              runner=lambda cmd, **k: played.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    v.say("Ho ho ho")
    wait_idle(v)
    v.say("Ho ho ho")
    wait_idle(v)
    assert synth.calls == ["Ho ho ho"] and len(played) == 2
    v.close()


def test_aplay_failure_is_swallowed(tmp_path):
    def bad_runner(cmd, **k):
        raise FileNotFoundError("aplay missing")

    v = Voice(cache_dir=str(tmp_path), synth=FakeSynth(), runner=bad_runner)
    v.say("Merry Christmas")
    wait_idle(v)
    assert v.busy is False
    v.close()


def test_synth_failure_is_swallowed(tmp_path):
    def bad_synth(text, path):
        raise RuntimeError("no voice model")

    v = Voice(cache_dir=str(tmp_path), synth=bad_synth,
              runner=lambda cmd, **k: subprocess.CompletedProcess(cmd, 1))
    v.say("Hello")
    wait_idle(v)
    assert v.busy is False
    v.close()


def test_disabled_voice_is_silent(tmp_path):
    v = Voice(cache_dir=str(tmp_path), enabled=False)
    v.say("anything")
    assert v.busy is False
    v.close()


def test_piper_synth_applies_santa_fx(tmp_path):
    import wave

    import numpy as np

    from santa.voice import PiperSynth

    class FakePiper:
        def synthesize(self, text, w, **kw):
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
            t = np.arange(22050) / 22050
            w.writeframes((0.3 * np.sin(2 * np.pi * 200 * t) * 32767).astype(np.int16).tobytes())

    calls = []

    def fx(x, sr):
        calls.append((len(x), sr))
        return x * 0.5

    synth = PiperSynth("unused.onnx", loader=lambda p: FakePiper(), fx=fx)
    out = tmp_path / "a.wav"
    synth("Ho ho ho", str(out))
    with wave.open(str(out)) as r:
        assert r.getframerate() == 22050 and r.getnframes() == 22050
    assert calls == [(22050, 22050)]


def test_prepare_renders_in_background(tmp_path):
    synth = FakeSynth()
    v = Voice(cache_dir=str(tmp_path), synth=synth, runner=lambda cmd, **k: subprocess.CompletedProcess(cmd, 0))
    v.prepare(["You win!", "Santa wins!"])
    end = time.time() + 2
    while len(synth.calls) < 2 and time.time() < end:
        time.sleep(0.01)
    assert sorted(synth.calls) == ["Santa wins!", "You win!"]
    v.say("You win!")
    wait_idle(v)
    assert len(synth.calls) == 2  # cache hit, no new render
    v.close()


def test_cache_is_capped(tmp_path):
    import os
    v = Voice(cache_dir=str(tmp_path), synth=FakeSynth(), runner=lambda cmd, **k: subprocess.CompletedProcess(cmd, 0),
              max_cache=5)
    for i in range(12):
        v.render(f"line {i}")
    wavs = [f for f in os.listdir(tmp_path) if f.endswith(".wav")]
    assert len(wavs) == 5
    v.close()


def test_warmup_loads_engine_even_when_cache_is_warm(tmp_path):
    loads = []

    def factory(model):
        loads.append(model)
        return FakeSynth()

    v = Voice(voice_model="m.onnx", cache_dir=str(tmp_path), synth_factory=factory,
              runner=lambda cmd, **k: subprocess.CompletedProcess(cmd, 0))
    (tmp_path / (v.path_for("Ho ho ho!").split("/")[-1])).write_bytes(b"RIFF")  # cached already
    v.warmup()
    end = time.time() + 2
    while not loads and time.time() < end:
        time.sleep(0.01)
    assert loads == ["m.onnx"]
    v.close()


def test_split_sentences_keeps_ellipses_and_merges_tiny_bits():
    from santa.voice import split_sentences
    assert split_sentences("Rock... paper... scissors... GO!") == ["Rock... paper... scissors... GO!"]
    assert split_sentences("Wait... hmm... just kidding! Here it really comes!") == \
        ["Wait... hmm... just kidding!", "Here it really comes!"]
    assert split_sentences("23! Give or take a reindeer. Ho ho!") == ["23! Give or take a reindeer.", "Ho ho!"]
    assert split_sentences("Ho ho ho ho! Visitor number 3? There you are.") == \
        ["Ho ho ho ho!", "Visitor number 3?", "There you are."]


def test_say_caches_per_sentence(tmp_path):
    played = []
    synth = FakeSynth()
    v = Voice(cache_dir=str(tmp_path), synth=synth,
              runner=lambda cmd, **k: played.append(cmd[-1]) or subprocess.CompletedProcess(cmd, 0))
    v.say("Hold your hand out, away from your face! Ready?")
    wait_idle(v)
    v.say("Where is that hand? Hold your hand out, away from your face!")
    wait_idle(v)
    assert synth.calls == ["Hold your hand out, away from your face!", "Ready?", "Where is that hand?"]
    assert played[0] == v.path_for("Hold your hand out, away from your face!")
    assert played[1] == v.path_for("Ready?") and len(played) == 4
    v.close()


def test_first_sentence_plays_while_the_rest_render(tmp_path):
    events = []

    def slow_synth(text, path):
        time.sleep(0.3 if text.startswith("Second") else 0.01)
        events.append("rendered " + text)
        open(path, "wb").write(b"RIFF")

    v = Voice(cache_dir=str(tmp_path), synth=slow_synth,
              runner=lambda cmd, **k: events.append("play " + cmd[-1]) or subprocess.CompletedProcess(cmd, 0))
    v.say("First sentence here! Second sentence takes a while.")
    wait_idle(v)
    assert events.index("play " + v.path_for("First sentence here!")) < \
        events.index("rendered Second sentence takes a while.")
    assert events[-1] == "play " + v.path_for("Second sentence takes a while.")
    v.close()


def test_prepare_caches_sentences(tmp_path):
    synth = FakeSynth()
    v = Voice(cache_dir=str(tmp_path), synth=synth, runner=lambda cmd, **k: subprocess.CompletedProcess(cmd, 0))
    v.prepare(["You win! Merry Christmas!"])
    end = time.time() + 2
    while len(synth.calls) < 2 and time.time() < end:
        time.sleep(0.01)
    v.say("Merry Christmas! You win!")
    wait_idle(v)
    assert sorted(synth.calls) == ["Merry Christmas!", "You win!"]
    v.close()


def test_speech_jumps_ahead_of_background_prepare(tmp_path):
    synth_calls = []

    def slow_synth(text, path):
        time.sleep(0.1)
        synth_calls.append(text)
        open(path, "wb").write(b"RIFF")

    v = Voice(cache_dir=str(tmp_path), synth=slow_synth, runner=lambda cmd, **k: subprocess.CompletedProcess(cmd, 0))
    v.prepare([f"Spare line number {i}." for i in range(6)])
    time.sleep(0.05)
    v.say("Now!")
    wait_idle(v)
    assert synth_calls.index("Now!") <= 1
    v.close()


def test_pause_marker_puts_exact_silence_between_words(tmp_path):
    import wave

    import numpy as np

    from santa.voice import PiperSynth

    said = []

    class FakePiper:  # 0.2 s of padding, 0.5 s of tone, 0.3 s of padding, like a real voice
        def synthesize(self, text, w, **kw):
            said.append(text)
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(1000)
            x = np.concatenate([np.zeros(200), np.full(500, 0.5), np.zeros(300)])
            w.writeframes((x * 32767).astype(np.int16).tobytes())

    out = tmp_path / "a.wav"
    PiperSynth("unused.onnx", loader=lambda p: FakePiper(), fx=lambda x, sr: x)("Rock... [1s] paper... [1s] GO!", str(out))
    assert said == ["Rock...", "paper...", "GO!"]  # the marker itself is never spoken
    with wave.open(str(out)) as r:
        x = np.frombuffer(r.readframes(r.getnframes()), np.int16)
    loud = np.flatnonzero(np.abs(x) > 1000)
    gaps = [int(g) - 1 for g in np.diff(loud) if g > 1]
    assert gaps == [1000, 1000]


def test_pause_markers_stay_in_one_sentence():
    from santa.voice import split_sentences
    line = "Rock... [1s] paper... [1s] scissors... [1s] GO!"
    assert split_sentences(line) == [line]
