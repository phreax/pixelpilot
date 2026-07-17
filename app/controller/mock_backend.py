"""Synthetic controller backend for development without hardware.

Produces gentle, deterministic motion so the twin, MIDI engine, and activity panel
can be exercised end-to-end. Selected via ``controller_backend: "mock"`` or the
``GAMEPAD_BACKEND=mock`` environment variable.
"""

from __future__ import annotations

import math
from time import monotonic

from app.controller.adapter import Snapshot
from app.state.store import ConnectionState


class MockBackend:
    def __init__(self) -> None:
        self._t0 = monotonic()

    def poll(self) -> Snapshot | None:
        t = monotonic() - self._t0
        snap: Snapshot = {
            "left_stick_x": 0.8 * math.sin(t * 0.9),
            "left_stick_y": 0.8 * math.cos(t * 0.7),
            "right_stick_x": 0.5 * math.sin(t * 1.3 + 1.0),
            "right_stick_y": 0.5 * math.sin(t * 0.5),
            "left_trigger": 0.5 + 0.5 * math.sin(t * 1.1),
            "right_trigger": 0.5 + 0.5 * math.cos(t * 0.8),
        }
        # Pulse each face button in turn so buttons visibly toggle.
        phase = int(t) % 4
        for i, cid in enumerate(("button_a", "button_b", "button_x", "button_y")):
            snap[cid] = 1.0 if i == phase else 0.0
        return snap

    def describe(self) -> ConnectionState:
        return ConnectionState(connected=True, controller_name="Mock Controller")

    def reconnect(self) -> None:  # nothing to open
        pass

    def close(self) -> None:
        pass
