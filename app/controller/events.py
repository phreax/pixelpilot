"""Normalized controller event (PRD §20).

Adapters translate raw device state into these; the UI and MIDI engine consume only
this shape. ``value`` is normalized: buttons 0.0/1.0, axes ~-1.0..1.0, triggers 0.0..1.0.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import monotonic
from typing import Literal

EventType = Literal["button", "axis", "trigger"]


@dataclass(slots=True)
class ControllerEvent:
    control_id: str
    event_type: EventType
    value: float
    pressed: bool | None = None
    timestamp: float = field(default_factory=monotonic)
