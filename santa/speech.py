"""Mix-and-match speech: a small grammar expanded with live context. No fixed announcements."""
import os
import random
import re
from collections import deque

import yaml

GRAMMAR_PATH = os.path.join(os.path.dirname(__file__), "grammar.yaml")
REF = re.compile(r"#([a-z_0-9]+)#")
SLOT = re.compile(r"\{([a-z_]+)\}")


class Speech:
    def __init__(self, path: str = GRAMMAR_PATH, rng=None, memory: int = 50):
        with open(path) as f:
            self.g = yaml.safe_load(f)
        self.rng = rng or random.Random()
        self.recent = deque(maxlen=memory)
        self.last_line = {}
        self.last_opener = {}

    def _tags(self, ctx):
        tags = set(ctx.get("tags", ()))
        if ctx.get("time_of_day"):
            tags.add(ctx["time_of_day"])
        if (ctx.get("streak") or 0) >= 2:
            tags.add("santa_streak")
        if (ctx.get("gifts_today") or 0) >= 10:
            tags.add("busy")
        return tags

    def _options(self, symbol, ctx, tags):
        out = []
        for alt in self.g[symbol]:
            if isinstance(alt, str):
                out.append(alt)
                continue
            if any(ctx.get(k) in (None, "", 0) for k in alt.get("need", [])):
                continue
            if alt.get("tags") and not (set(alt["tags"]) & tags):
                continue
            out.append(alt["t"])
        return out

    def _expand(self, symbol, ctx, tags, depth=0):
        if depth > 12:
            raise RecursionError(symbol)
        opts = self._options(symbol, ctx, tags)
        if not opts:
            return ""
        text = self.rng.choice(opts)
        text = REF.sub(lambda m: self._expand(m.group(1), ctx, tags, depth + 1), text)
        return text

    @staticmethod
    def _tidy(text):
        text = re.sub(r"\s+", " ", text).strip()
        text = re.sub(r"\s+([,.!?])", r"\1", text)
        return text[:1].upper() + text[1:]

    def say(self, symbol: str, **ctx) -> str:
        if symbol not in self.g:
            raise KeyError(symbol)
        tags = self._tags(ctx)
        fill = {k: ("" if v is None else str(v)) for k, v in ctx.items()}
        best = fresh = differs = None
        last = self.last_line.get(symbol)
        for _ in range(40):
            raw = self._expand(symbol, ctx, tags)
            line = self._tidy(SLOT.sub(lambda m: fill.get(m.group(1), m.group(0)), raw))
            opener = line.split(" ")[0]
            best = best or line
            if line != last:
                differs = differs or line
            if line not in self.recent and self.last_opener.get(symbol) != opener:
                fresh = line
                break
            if line not in self.recent:
                fresh = fresh or line
        best = fresh or differs or best  # small pools: at least never the same line twice in a row
        self.last_line[symbol] = best
        self.recent.append(best)
        self.last_opener[symbol] = best.split(" ")[0]
        return best
