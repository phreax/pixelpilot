"""Factory default profile: the complete default MIDI CC map (PRD §17).

Every control maps to CC on channel 1. Sticks default to absolute momentary XY CC
values. D-pad directions default to paired incremental CC controls: up/down share
one CC, left/right share another.
"""

from __future__ import annotations

from app.config import DEFAULT_AXIS_SMOOTHING, DEFAULT_DEADZONE
from app.controller import control_ids
from app.profiles.models import MidiMapping, Profile

DEFAULT_PROFILE_NAME = "Default"

_LINKED_DPAD_DEFAULT_CC = {
    "dpad_down": control_ids.get_control("dpad_up").default_cc,
    "dpad_right": control_ids.get_control("dpad_left").default_cc,
}


def default_mapping(control_id: str) -> MidiMapping:
    """Return the factory mapping for a single control."""
    control = control_ids.get_control(control_id)
    trigger = control.kind == "trigger"
    dpad = control.group == "dpad"
    return MidiMapping(
        control_id=control_id,
        message_type="cc",
        channel=1,
        number=_LINKED_DPAD_DEFAULT_CC.get(control_id, control.default_cc),
        mode="continuous" if trigger or dpad else "momentary",
        minimum=0,
        maximum=127,
        deadzone=DEFAULT_DEADZONE if control.kind == "axis" else 0.0,
        smoothing=DEFAULT_AXIS_SMOOTHING if control.kind == "axis" else 0.0,
        invert=False,
        curve="linear",
        enabled=True,
    )


def default_profile(name: str = DEFAULT_PROFILE_NAME) -> Profile:
    """Return a fresh Default profile covering every control."""
    return Profile(
        name=name,
        midi_output=None,
        mappings={cid: default_mapping(cid) for cid in control_ids.CONTROL_IDS},
    )
