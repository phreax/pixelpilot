"""Stable control IDs and the canonical control registry (PRD §10, §17, §23).

This is the single source of truth for *which* controls exist, how they are grouped,
their human labels, and their default MIDI CC numbers. Raw platform-specific values
must never leak past the adapter — everything downstream keys off these IDs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

# The kind of normalized signal a control produces.
#   button  — digital on/off
#   axis    — bipolar analog stick axis, roughly -1.0..1.0
#   trigger — unipolar analog trigger, 0.0..1.0
ControlKind = Literal["button", "axis", "trigger"]

# Coarse grouping used purely for UI ordering/labels.
ControlGroup = Literal["stick", "face", "dpad", "shoulder", "trigger", "system"]


@dataclass(frozen=True, slots=True)
class ControlDef:
    """Static definition of a single normalized control."""

    control_id: str
    label: str
    kind: ControlKind
    group: ControlGroup
    default_cc: int


# Order here is the order shown in the Controls list (PRD §10).
CONTROLS: tuple[ControlDef, ...] = (
    ControlDef("left_stick_x", "Left Stick — X Axis", "axis", "stick", 16),
    ControlDef("left_stick_y", "Left Stick — Y Axis", "axis", "stick", 17),
    ControlDef("right_stick_x", "Right Stick — X Axis", "axis", "stick", 18),
    ControlDef("right_stick_y", "Right Stick — Y Axis", "axis", "stick", 19),
    ControlDef("button_a", "A Button", "button", "face", 20),
    ControlDef("button_b", "B Button", "button", "face", 21),
    ControlDef("button_x", "X Button", "button", "face", 22),
    ControlDef("button_y", "Y Button", "button", "face", 23),
    ControlDef("dpad_up", "D-Pad Up", "button", "dpad", 24),
    ControlDef("dpad_down", "D-Pad Down", "button", "dpad", 25),
    ControlDef("dpad_left", "D-Pad Left", "button", "dpad", 26),
    ControlDef("dpad_right", "D-Pad Right", "button", "dpad", 27),
    ControlDef("left_stick_press", "Left Stick Press", "button", "stick", 28),
    ControlDef("right_stick_press", "Right Stick Press", "button", "stick", 29),
    ControlDef("left_shoulder", "Left Shoulder", "button", "shoulder", 30),
    ControlDef("right_shoulder", "Right Shoulder", "button", "shoulder", 31),
    ControlDef("left_trigger", "Left Trigger", "trigger", "trigger", 32),
    ControlDef("right_trigger", "Right Trigger", "trigger", "trigger", 33),
    ControlDef("button_minus", "Minus", "button", "system", 34),
    ControlDef("button_plus", "Plus", "button", "system", 35),
    ControlDef("button_home", "Home", "button", "system", 36),
    ControlDef("button_utility_1", "Utility 1", "button", "system", 37),
    ControlDef("button_utility_2", "Utility 2", "button", "system", 38),
)

# Fast lookups.
CONTROLS_BY_ID: dict[str, ControlDef] = {c.control_id: c for c in CONTROLS}
CONTROL_IDS: tuple[str, ...] = tuple(c.control_id for c in CONTROLS)

# Logical stick axis pairs, used by the twin's direction triangles.
STICKS: dict[str, tuple[str, str]] = {
    "left_stick": ("left_stick_x", "left_stick_y"),
    "right_stick": ("right_stick_x", "right_stick_y"),
}

DPAD_DIRECTIONS: tuple[str, ...] = (
    "dpad_up", "dpad_down", "dpad_left", "dpad_right",
)

DPAD_PAIRS: dict[str, tuple[str, str]] = {
    "dpad_y": ("dpad_up", "dpad_down"),
    "dpad_x": ("dpad_right", "dpad_left"),
}

DPAD_DIRECTION_SIGN: dict[str, int] = {
    "dpad_up": 1,
    "dpad_right": 1,
    "dpad_down": -1,
    "dpad_left": -1,
}


def get_control(control_id: str) -> ControlDef:
    """Return the :class:`ControlDef` for ``control_id`` or raise ``KeyError``."""
    return CONTROLS_BY_ID[control_id]


def is_analog(control_id: str) -> bool:
    """True for axis/trigger controls (continuous), False for digital buttons."""
    return CONTROLS_BY_ID[control_id].kind in ("axis", "trigger")
