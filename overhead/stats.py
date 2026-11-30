"""Today's tally: planes seen, top destination/aircraft, busiest hour, closest and highest pass."""
from __future__ import annotations

import collections
import datetime as dt
import json
import time

from . import config


class Stats:
    SAVE_EVERY = 300  # seconds: keeps memory-card writes rare

    def __init__(self):
        self.path = config.STATE_DIR / "today.json"
        self.day = dt.date.today().isoformat()
        self.seen: dict[str, dict] = {}
        self.saved_at = time.time()
        try:
            raw = json.loads(self.path.read_text())
            if raw.get("day") == self.day:
                self.seen = raw.get("seen", {})
        except Exception:
            pass

    def _roll(self) -> None:
        today = dt.date.today().isoformat()
        if today != self.day:
            self.day, self.seen = today, {}

    def record(self, hex_id: str, flight: str, dest_code: str, type_code: str, dist_nm: float, alt_ft: int | None,
               city: str = "") -> None:
        self._roll()
        now = time.time()
        rec = self.seen.get(hex_id)
        if rec is None:
            rec = self.seen[hex_id] = {"flight": flight, "dest": dest_code, "city": city, "type": type_code,
                                        "first": now, "last": now, "closest": dist_nm, "highest": alt_ft or 0}
        rec["last"] = now
        rec["closest"] = min(rec["closest"], dist_nm)
        rec["highest"] = max(rec["highest"], alt_ft or 0)
        if dest_code and not rec.get("dest"):
            rec["dest"], rec["city"] = dest_code, city

    @property
    def count(self) -> int:
        self._roll()
        return len(self.seen)

    def summary(self) -> dict:
        self._roll()
        recs = list(self.seen.values())
        dests = collections.Counter(r["dest"] for r in recs if r.get("dest"))
        types = collections.Counter(r["type"] for r in recs if r.get("type"))
        hours = collections.Counter(dt.datetime.fromtimestamp(r["first"]).hour for r in recs)
        closest = min((r["closest"] for r in recs), default=None)
        highest = max((r["highest"] for r in recs), default=0)
        recent = sorted(recs, key=lambda r: r["last"], reverse=True)
        return {
            "count": len(recs),
            "top_dest": dests.most_common(1)[0] if dests else None,
            "top_type": types.most_common(1)[0] if types else None,
            "busiest_hour": hours.most_common(1)[0][0] if hours else None,
            "closest": closest,
            "highest": highest,
            "recent": recent,
        }

    def maybe_save(self, force: bool = False) -> None:
        if force or time.time() - self.saved_at > self.SAVE_EVERY:
            config.STATE_DIR.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"day": self.day, "seen": self.seen}))
            self.saved_at = time.time()
