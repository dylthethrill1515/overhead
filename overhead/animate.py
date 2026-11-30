"""Split-flap timing: each changed tile flips 3 times (two letters before the new one), 0.42 s per flip,
starting one after another in reading order."""
from __future__ import annotations

from dataclasses import dataclass

FLIP = 0.42      # seconds per flap
STAGGER = 0.02   # seconds between neighbouring tiles starting
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"


def steps(old: str, new: str) -> list[str]:
    old, new = old or " ", new or " "
    if old == new:
        return [new]
    for s in (LETTERS, DIGITS):
        if new in s:
            i = s.index(new)
            return [old, s[(i - 2) % len(s)], s[(i - 1) % len(s)], new]
    return [old, new]


@dataclass
class Job:
    seq: list
    start: float

    def state(self, t: float):
        """('still', ch) or ('flip', cur, nxt, q)."""
        el = t - self.start
        if el < 0:
            return ("still", self.seq[0])
        k = int(el // FLIP)
        if k >= len(self.seq) - 1:
            return ("still", self.seq[-1])
        return ("flip", self.seq[k], self.seq[k + 1], (el % FLIP) / FLIP)

    def done(self, t: float) -> bool:
        return t - self.start >= FLIP * (len(self.seq) - 1)


class Animator:
    def __init__(self):
        self.shown: dict[str, str] = {}   # tile key -> character currently settled on screen
        self.jobs: dict[str, Job] = {}

    def update(self, tiles, now: float, fresh: bool = False) -> None:
        """New target scene. `fresh` = layout changed, so every tile flips in from blank."""
        if fresh:
            self.shown = {}
            self.jobs = {}
        n = 0
        for t in tiles:
            cur = self.current(t.key, now)
            if cur == t.char and t.key not in self.jobs:
                self.shown[t.key] = t.char
                continue
            if cur == t.char:
                continue
            self.jobs[t.key] = Job(steps(cur, t.char), now + n * STAGGER)
            n += 1

    def current(self, key: str, now: float) -> str:
        j = self.jobs.get(key)
        if j:
            st = j.state(now)
            return st[1] if st[0] == "still" else st[2]
        return self.shown.get(key, " ")

    def state(self, key: str, now: float):
        j = self.jobs.get(key)
        if not j:
            return ("still", self.shown.get(key, " "))
        st = j.state(now)
        if j.done(now):
            self.shown[key] = j.seq[-1]
            del self.jobs[key]
        return st

    @property
    def busy(self) -> bool:
        return bool(self.jobs)
