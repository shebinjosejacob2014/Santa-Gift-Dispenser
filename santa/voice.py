"""Offline Santa voice: Piper TTS rendered to a WAV cache, played with aplay."""
import hashlib
import os
import queue
import re
import subprocess
import threading
import wave

LENGTH_SCALE = 1.12  # a touch slower than default for clarity
MIN_SENTENCE = 8  # shorter bits ("23!") stay glued to the next sentence

PAUSE = re.compile(r"\s*\[(\d+(?:\.\d+)?)s\]\s*")  # "Rock... [1s] paper...": one second of silence between them
_SENTENCE_END = re.compile(r"(?<!\.\.)(?<=[.!?])\s+")


def split_sentences(text: str):
    """Split a line into sentences, so each is cached and the first can play while the rest render.
    "..." is a dramatic pause, not a sentence end."""
    out = []
    for part in _SENTENCE_END.split(text.strip()):
        if not part:
            continue
        if out and len(out[-1]) < MIN_SENTENCE:
            out[-1] = out[-1] + " " + part
        else:
            out.append(part)
    return out


def _load_piper(model_path):
    from piper.voice import PiperVoice
    return PiperVoice.load(model_path)


def _default_fx(x, sr):
    from santa.santa_fx import clear_voice
    return clear_voice(x, sr)


class PiperSynth:
    """Loads the Piper voice once; renders text, then compresses it for a clear, loud delivery."""

    def __init__(self, model_path: str, loader=_load_piper, fx=_default_fx):
        self.voice = loader(model_path)
        self.fx = fx
        self._lock = threading.Lock()

    def _speak_part(self, text: str):
        """Piper audio for one piece of text: (samples in -1..1, sample rate)."""
        import io

        import numpy as np
        buf = io.BytesIO()
        with self._lock:
            with wave.open(buf, "wb") as w:
                self.voice.synthesize(text, w, length_scale=LENGTH_SCALE, sentence_silence=0.35)
        buf.seek(0)
        with wave.open(buf, "rb") as r:
            sr = r.getframerate()
            x = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(np.float64) / 32768
        return x, sr

    @staticmethod
    def _trim(x):
        """Cut the quiet padding Piper adds around speech, so pauses have their exact length."""
        import numpy as np
        loud = np.flatnonzero(np.abs(x) > 0.02 * np.abs(x).max()) if len(x) else []
        return x[loud[0]:loud[-1] + 1] if len(loud) else x

    def __call__(self, text: str, path: str):
        import numpy as np
        parts = PAUSE.split(text)  # [words, seconds, words, seconds, words]
        x, sr = self._speak_part(parts[0])
        if len(parts) > 1:
            pieces = [self._trim(x)]
            for secs, words in zip(parts[1::2], parts[2::2]):
                pieces += [np.zeros(int(float(secs) * sr)), self._trim(self._speak_part(words)[0])]
            x = np.concatenate(pieces)
        y = self.fx(x, sr)
        tmp = path + ".tmp"
        with wave.open(tmp, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
        os.replace(tmp, path)


class Voice:
    def __init__(self, voice_model: str = None, cache_dir: str = "cache", runner=subprocess.run,
                 synth=None, enabled: bool = True, device: str = None, max_cache: int = 300,
                 synth_factory=None):
        self.cache_dir, self.runner, self.enabled, self.device = cache_dir, runner, enabled, device
        os.makedirs(cache_dir, exist_ok=True)
        self._synth, self._model = synth, voice_model
        self._synth_factory = synth_factory or PiperSynth
        self.max_cache = max_cache
        self._render_lock = threading.Lock()
        self._urgent = 0  # speech renders waiting; background prepare steps aside meanwhile
        self._urgent_lock = threading.Lock()
        self._no_urgent = threading.Event()
        self._no_urgent.set()
        self._prep_q = queue.Queue()
        threading.Thread(target=self._prep_run, daemon=True).start()
        self._q = queue.Queue()
        self._pending = 0
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def busy(self) -> bool:
        return self._pending > 0

    def path_for(self, text: str) -> str:
        return os.path.join(self.cache_dir, hashlib.sha1(text.encode()).hexdigest() + ".wav")

    def _get_synth(self):
        if self._synth is None and self._model:
            self._synth = self._synth_factory(self._model)
        return self._synth

    def render(self, text: str) -> str:
        """Ensure text is in the cache; returns the wav path (or None on failure)."""
        path = self.path_for(text)
        with self._render_lock:
            return self._render_locked(text, path)

    def _urgent_add(self, n):
        with self._urgent_lock:
            self._urgent += n
            if self._urgent > 0:
                self._no_urgent.clear()
            else:
                self._no_urgent.set()

    def _render_urgent(self, text):
        self._urgent_add(1)
        try:
            return self.render(text)
        finally:
            self._urgent_add(-1)

    def _speak(self, text):
        """Play a line sentence by sentence; later sentences render while earlier ones play."""
        parts = split_sentences(text)
        ahead = None
        if len(parts) > 1:
            self._urgent_add(1)

            def render_rest():
                try:
                    for p in parts[1:]:
                        self.render(p)
                except Exception as e:
                    print(f"[voice] render failed: {e}", flush=True)
                finally:
                    self._urgent_add(-1)
            ahead = threading.Thread(target=render_rest, daemon=True)
        for i, p in enumerate(parts):
            path = self._render_urgent(p)
            if i == 0 and ahead:
                ahead.start()
            if path and os.path.exists(path):
                self._play(path)

    def _render_locked(self, text, path):
        if not os.path.exists(path):
            synth = self._get_synth()
            if synth is None:
                return None
            synth(text, path)
            self._prune()
        else:
            os.utime(path)  # mark as recently used
        return path

    def _prune(self):
        wavs = [os.path.join(self.cache_dir, f) for f in os.listdir(self.cache_dir) if f.endswith(".wav")]
        if len(wavs) <= self.max_cache:
            return
        wavs.sort(key=lambda f: os.path.getmtime(f))
        for f in wavs[:len(wavs) - self.max_cache]:
            try:
                os.remove(f)
            except OSError:
                pass

    def warmup(self):
        """Load the voice engine in the background now (it stalls Python ~5 s while loading)."""
        if not self.enabled:
            return

        def load():
            with self._render_lock:
                try:
                    self._get_synth()
                except Exception as e:
                    print(f"[voice] warmup failed: {e}", flush=True)
        threading.Thread(target=load, daemon=True).start()

    def prepare(self, texts):
        """Render lines in the background so a later say() plays instantly."""
        for t in texts:
            for p in split_sentences(t):
                self._prep_q.put(p)

    def _prep_run(self):
        while True:
            t = self._prep_q.get()
            if t is None:
                return
            try:
                self._no_urgent.wait()
                self.render(t)
            except Exception as e:
                print(f"[voice] prepare failed: {e}", flush=True)

    def _play(self, path):
        cmd = ["aplay", "-q"] + (["-D", self.device] if self.device else []) + [path]
        self.runner(cmd, check=False, timeout=30)

    def _run(self):
        while True:
            item = self._q.get()
            if item is None:
                return
            kind, value = item
            try:
                if kind == "say":
                    self._speak(value)
                elif os.path.exists(value):
                    self._play(value)
            except Exception as e:  # missing speaker / model must never crash the game
                print(f"[voice] {kind} failed: {e}")
            finally:
                with self._lock:
                    self._pending -= 1

    def _enqueue(self, kind, value):
        if not self.enabled:
            return
        with self._lock:
            self._pending += 1
        self._q.put((kind, value))

    def say(self, text: str):
        self._enqueue("say", text)

    def sfx(self, name: str):
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "sfx", name + ".wav")
        if os.path.exists(path):
            self._enqueue("sfx", path)

    def flush(self):
        """Drop queued (not yet playing) lines."""
        while True:
            try:
                item = self._q.get_nowait()
            except queue.Empty:
                return
            with self._lock:
                self._pending -= 1

    def prewarm(self, texts):
        for t in texts:
            try:
                for part in split_sentences(t):
                    self.render(part)
            except Exception as e:
                print(f"[voice] prewarm failed: {e}")
                return

    def close(self):
        self._prep_q.put(None)
        self._q.put(None)
        self._thread.join(timeout=1)
