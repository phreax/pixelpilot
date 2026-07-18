"""Mapping and profile data model with pure (de)serialization (PRD §13-16, §20-21).

No I/O here — the repository owns files. Serialization is total and defensive:
unknown fields are ignored and missing fields fall back to sane defaults so a stale
or partially-hand-edited profile still loads.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from app.controller import control_ids

MessageType = Literal["cc", "note"]
Mode = Literal["momentary", "toggle", "continuous"]
Curve = Literal["linear", "soft", "exponential"]


@dataclass(slots=True)
class MidiMapping:
    """How one normalized control becomes MIDI (PRD §20)."""

    control_id: str
    message_type: MessageType = "cc"
    channel: int = 1               # 1..16 (user-facing)
    number: int = 0               # CC or note number, 0..127
    mode: Mode = "momentary"
    minimum: int = 0              # output MIDI min, 0..127
    maximum: int = 127            # output MIDI max, 0..127
    deadzone: float = 0.0
    smoothing: float = 0.0
    invert: bool = False
    curve: Curve = "linear"
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("control_id")  # stored as the mapping's key, not inside it
        return data

    @classmethod
    def from_dict(cls, control_id: str, data: dict[str, Any]) -> "MidiMapping":
        base = cls(control_id=control_id)
        for key in (
            "message_type", "channel", "number", "mode", "minimum", "maximum",
            "deadzone", "smoothing", "invert", "curve", "enabled",
        ):
            if key in data and data[key] is not None:
                setattr(base, key, data[key])
        return normalize_mapping(base)


@dataclass(slots=True)
class Profile:
    """A named set of mappings for every control."""

    name: str
    midi_output: str | None = None
    mappings: dict[str, MidiMapping] = field(default_factory=dict)

    def get(self, control_id: str) -> MidiMapping | None:
        return self.mappings.get(control_id)

    def to_dict(self) -> dict[str, Any]:
        from app.config import PROFILE_SCHEMA_VERSION

        return {
            "schema_version": PROFILE_SCHEMA_VERSION,
            "profile_name": self.name,
            "midi_output": self.midi_output,
            "mappings": {cid: m.to_dict() for cid, m in self.mappings.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Profile":
        raw = data.get("mappings", {})
        mappings = {
            cid: MidiMapping.from_dict(cid, m)
            for cid, m in raw.items()
            if cid in control_ids.CONTROLS_BY_ID and isinstance(m, dict)
        }
        return cls(
            name=str(data.get("profile_name", "Untitled")),
            midi_output=data.get("midi_output"),
            mappings=mappings,
        )


def normalize_mapping(mapping: MidiMapping) -> MidiMapping:
    """Clamp mode/type combinations to what each control kind can actually emit."""
    control = control_ids.CONTROLS_BY_ID.get(mapping.control_id)
    if control is None:
        return mapping
    if control.kind == "axis":
        mapping.message_type = "cc"
        if mapping.mode not in ("momentary", "continuous"):
            mapping.mode = "momentary"
    elif control.kind == "trigger":
        if mapping.mode not in ("continuous", "momentary", "toggle"):
            mapping.mode = "continuous"
        if mapping.mode == "continuous":
            mapping.message_type = "cc"
    elif control.group == "dpad":
        if mapping.mode not in ("continuous", "momentary", "toggle"):
            mapping.mode = "continuous"
        if mapping.mode == "continuous":
            mapping.message_type = "cc"
    else:
        if mapping.mode == "continuous":
            mapping.mode = "momentary"
    return mapping


def normalize_profile(profile: Profile) -> Profile:
    for mapping in profile.mappings.values():
        normalize_mapping(mapping)
    return profile
