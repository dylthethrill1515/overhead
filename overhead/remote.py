"""The Bluetooth remote (any key on it): short press = landscape/portrait, hold 1 s = clock on/off.

The 8BitDo Micro in keyboard mode (and most Bluetooth clickers) show up as a keyboard, so any key works.
"""
from __future__ import annotations

import logging
import select
import time

log = logging.getLogger("overhead.remote")
HOLD = 1.0

try:
    import evdev  # Linux only (the Pi)
except ImportError:  # Mac preview: keyboard keys in the window instead
    evdev = None


class Remote:
    def __init__(self):
        self.devices = {}
        self.down_at: dict = {}
        self.fired_long: set = set()
        self.scan_at = 0.0

    def _scan(self) -> None:
        if not evdev or time.time() - self.scan_at < 10:
            return
        self.scan_at = time.time()
        for path in evdev.list_devices():
            if path in self.devices:
                continue
            try:
                d = evdev.InputDevice(path)
                if evdev.ecodes.EV_KEY in d.capabilities():
                    self.devices[path] = d
                    log.info("input device: %s", d.name)
            except OSError:
                pass

    def poll(self) -> list[str]:
        """Returns actions: 'orientation' or 'clock'."""
        actions = []
        self._scan()
        if self.devices:
            try:
                ready, _, _ = select.select(list(self.devices.values()), [], [], 0)
            except (OSError, ValueError):
                ready = []
            for d in ready:
                try:
                    for e in d.read():
                        if e.type != evdev.ecodes.EV_KEY:
                            continue
                        if e.value == 1:
                            self.down_at[e.code] = time.time()
                        elif e.value == 0 and e.code in self.down_at:
                            held = time.time() - self.down_at.pop(e.code)
                            if e.code in self.fired_long:
                                self.fired_long.discard(e.code)
                            elif held < HOLD:
                                actions.append("orientation")
                except OSError:  # remote went to sleep / disconnected
                    self.devices = {p: x for p, x in self.devices.items() if x is not d}
        for code, t in list(self.down_at.items()):
            if code not in self.fired_long and time.time() - t >= HOLD:
                self.fired_long.add(code)
                actions.append("clock")
        return actions
