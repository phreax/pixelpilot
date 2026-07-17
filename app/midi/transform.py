"""Pure controller-value -> MIDI-value math (PRD §14, §15).

No I/O, no state — every function is total and unit-tested. The analog pipeline is:

    raw -> dead-zone -> optional inversion -> response curve -> normalized range
        -> MIDI range -> integer 0..127
"""

from __future__ import annotations

from app.profiles.models import MidiMapping


def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def apply_deadzone(value: float, deadzone: float) -> float:
    """Zero out |value| below ``deadzone`` and rescale the remainder to keep
    full range at the extremes (so output still reaches 1.0)."""
    if deadzone <= 0.0:
        return clamp(value, -1.0, 1.0)
    magnitude = abs(value)
    if magnitude <= deadzone:
        return 0.0
    scaled = (magnitude - deadzone) / (1.0 - deadzone)
    return clamp(scaled if value >= 0 else -scaled, -1.0, 1.0)


def apply_curve(value: float, curve: str) -> float:
    """Shape a value in [-1, 1], preserving sign. Curves act on magnitude."""
    sign = -1.0 if value < 0 else 1.0
    magnitude = clamp(abs(value), 0.0, 1.0)
    if curve == "soft":            # gentler near center (square root)
        magnitude = magnitude ** 0.5
    elif curve == "exponential":   # steeper near center (square)
        magnitude = magnitude ** 2.0
    # "linear" and unknown curves pass through.
    return sign * magnitude


def scale_to_midi(normalized: float, minimum: int, maximum: int) -> int:
    """Map a unipolar 0..1 value onto the inclusive MIDI [minimum, maximum]."""
    normalized = clamp(normalized, 0.0, 1.0)
    lo, hi = int(minimum), int(maximum)
    span = hi - lo
    return lo + int(round(normalized * span))


def axis_to_midi(raw: float, mapping: MidiMapping) -> int:
    """Full analog pipeline for a bipolar axis (~-1..1) -> MIDI 0..127.

    A centered stick (0.0) maps to the middle of the output range.
    """
    value = apply_deadzone(raw, mapping.deadzone)
    if mapping.invert:
        value = -value
    value = apply_curve(value, mapping.curve)
    normalized = (value + 1.0) / 2.0  # -1..1 -> 0..1
    return scale_to_midi(normalized, mapping.minimum, mapping.maximum)


def trigger_to_midi(raw: float, mapping: MidiMapping) -> int:
    """Analog trigger pipeline for a unipolar 0..1 value -> MIDI."""
    value = clamp(raw, 0.0, 1.0)
    if mapping.deadzone > 0.0 and value <= mapping.deadzone:
        value = 0.0
    if mapping.invert:
        value = 1.0 - value
    # Curve on a unipolar signal: reuse the magnitude shaping directly.
    value = abs(apply_curve(value, mapping.curve))
    return scale_to_midi(value, mapping.minimum, mapping.maximum)


def button_to_midi(pressed: bool, mapping: MidiMapping) -> int:
    """Momentary button value: press -> maximum, release -> minimum."""
    return int(mapping.maximum if pressed else mapping.minimum)
