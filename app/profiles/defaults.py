"""Factory default profile: the complete default MIDI CC map (PRD §17).

Every control maps to CC on channel 1 using its registry default number. Analog
controls (sticks/triggers) are continuous; digital controls are momentary 127/0.
"""

from __future__ import annotations

from app.config import DEFAULT_DEADZONE
from app.controller import control_ids
from app.profiles.models import MidiMapping, Profile

DEFAULT_PROFILE_NAME = "Default"


def default_mapping(control_id: str) -> MidiMapping:
    """Return the factory mapping for a single control."""
    control = control_ids.get_control(control_id)
    analog = control.kind in ("axis", "trigger")
    return MidiMapping(
        control_id=control_id,
        message_type="cc",
        channel=1,
        number=control.default_cc,
        mode="continuous" if analog else "momentary",
        minimum=0,
        maximum=127,
        deadzone=DEFAULT_DEADZONE if control.kind == "axis" else 0.0,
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
