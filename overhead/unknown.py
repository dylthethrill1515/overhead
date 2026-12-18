"""Remembers aircraft types the board has no 10-tile name for, so they can be added later.

The list lives in ~/.overhead/unknown-types.json and is saved at most every 10 minutes
(to spare the memory card). To see it on the Pi:

    cd ~/overhead && python3 -m overhead.unknown
"""
from __future__ import annotations

import json
import logging
import time

from . import config, names

log = logging.getLogger("overhead")

PATH_NAME = "unknown-types.json"
SAVE_EVERY = 600
MAX_PLANES = 50   # distinct aircraft remembered per type (enough to count, keeps the file small)


class UnknownTypes:
    def __init__(self):
        self.path = config.STATE_DIR / PATH_NAME
        self.saved_at = time.time()
        self.dirty = False
        try:
            self.types: dict = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.types = {}
        self.counted: set = set()   # (type, aircraft) already counted since the board started
        for e in self.types.values():   # undo the old over-count (it re-counted planes past the first 50)
            if e.get("seen", 0) > 4 * max(1, len(e.get("planes", []))) and len(e.get("planes", [])) >= MAX_PLANES:
                e["seen"] = len(e["planes"])
                self.dirty = True

    def observe(self, planes) -> None:
        now = int(time.time())
        for a in planes:
            code = (a.type_code or "").upper()
            if code in names.BOARD:
                continue
            key = code or "(no type)"
            e = self.types.setdefault(key, {"first": now, "planes": [], "seen": 0})
            if code and not e.get("desc") and getattr(a, "desc", ""):
                e["desc"] = a.desc
            e["shows"] = names.aircraft_name(code) or "UNKNOWN"
            if a.hex not in e["planes"] and (key, a.hex) not in self.counted:
                if len(e["planes"]) < MAX_PLANES:
                    e["planes"].append(a.hex)
                if len(self.counted) > 50000:
                    self.counted.clear()
                self.counted.add((key, a.hex))
                e["seen"] += 1
                e["example"] = " ".join(x for x in (a.callsign, a.registration) if x)
                self.dirty = True
            e["last"] = now
        if self.dirty and time.time() - self.saved_at > SAVE_EVERY:
            self.save()

    def save(self) -> None:
        if not self.dirty:
            return
        try:
            config.STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.types))
            tmp.replace(self.path)
            self.dirty, self.saved_at = False, time.time()
        except OSError as e:
            log.warning("could not save unknown types: %s", e)


def report(types: dict) -> str:
    """Readable list, most-seen first. Types added to the board since they were logged are skipped."""
    rows = [(k, v) for k, v in types.items() if k not in names.BOARD]
    if not rows:
        return "No unknown aircraft types logged yet."
    rows.sort(key=lambda kv: (-kv[1].get("seen", 0), kv[0]))
    out = [f"{'CODE':<10}{'SEEN':>5}  {'SHOWS NOW':<12}{'DESCRIPTION':<28}{'LAST SEEN':<17}EXAMPLE"]
    for k, v in rows:
        last = time.strftime("%Y-%m-%d %H:%M", time.localtime(v.get("last", 0)))
        out.append(f"{k:<10}{v.get('seen', 0):>5}  {v.get('shows', ''):<12}{v.get('desc', '')[:27]:<28}"
                   f"{last:<17}{v.get('example', '')}")
    return "\n".join(out)


if __name__ == "__main__":
    try:
        data = json.loads((config.STATE_DIR / PATH_NAME).read_text())
    except (OSError, ValueError):
        data = {}
    print(report(data))
