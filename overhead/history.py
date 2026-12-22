"""Flights with no destination, day by day: `python3 -m overhead.history` (last 3 days) or `... history 7`."""
from __future__ import annotations

import datetime as dt
import json
import sys

from . import config


def main(days: int = 3) -> None:
    lists = []
    for back in range(days - 1, -1, -1):
        day = (dt.date.today() - dt.timedelta(days=back)).isoformat()
        f = config.STATE_DIR / ("today.json" if back == 0 else f"history/{day}.json")
        try:
            raw = json.loads(f.read_text())
            seen = raw.get("seen", {}) if raw.get("day") == day else None
        except (OSError, ValueError):
            seen = None
        lists.append((day, seen))
    for day, seen in lists:
        if seen is None:
            print(f"{day}: no list saved")
            continue
        recs = list(seen.values())
        unknown = [r["flight"] for r in recs if not r.get("dest")]
        print(f"{day}: {len(recs)} planes, {len(unknown)} with no destination: {' '.join(unknown)}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 3)
