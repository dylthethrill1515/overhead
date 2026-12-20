"""The Bluetooth remote (any key on it): each press shows the next screen (photos, Board 3, Board 2, busy sky, clock).

Phone camera clickers ("AB Shutter3"), the 8BitDo Micro in keyboard mode and most Bluetooth
clickers show up as a keyboard, so any key works. Clickers that send two keys per click
(Volume Up + Enter) count as one press.
"""
from __future__ import annotations

import logging
import select
import time

log = logging.getLogger("overhead.remote")
ONE_PRESS = 0.6  # key-ups this close together are one click

try:
    import evdev  # Linux only (the Pi)
except ImportError:  # Mac preview: keyboard keys in the window instead
    evdev = None


class Remote:
    def __init__(self):
        self.devices = {}
        self.scan_at = 0.0
        self.last_press = 0.0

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
        """Returns actions: 'clock'."""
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
                        if e.value == 0 and time.time() - self.last_press > ONE_PRESS:  # key released
                            self.last_press = time.time()
                            actions.append("clock")
                except OSError:  # remote went to sleep / disconnected
                    self.devices = {p: x for p, x in self.devices.items() if x is not d}
        return actions
