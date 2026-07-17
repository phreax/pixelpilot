"""Unit tests for the pure MIDI transform pipeline (PRD §31, epic task 5)."""

from __future__ import annotations

import pytest

from app.midi import transform
from app.profiles.models import MidiMapping


def axis(**kw) -> MidiMapping:
    return MidiMapping(control_id="left_stick_x", message_type="cc", mode="continuous", **kw)


def test_centered_axis_maps_to_middle():
    assert transform.axis_to_midi(0.0, axis()) == 64


def test_axis_extremes_hit_bounds():
    assert transform.axis_to_midi(-1.0, axis()) == 0
    assert transform.axis_to_midi(1.0, axis()) == 127


def test_deadzone_zeros_small_values_to_midpoint():
    m = axis(deadzone=0.2)
    # Inside the dead zone → treated as centered → midpoint.
    assert transform.axis_to_midi(0.1, m) == 64
    assert transform.axis_to_midi(-0.15, m) == 64


def test_deadzone_still_reaches_full_range():
    m = axis(deadzone=0.2)
    assert transform.axis_to_midi(1.0, m) == 127
    assert transform.axis_to_midi(-1.0, m) == 0


def test_invert_mirrors_output():
    m = axis(invert=True)
    assert transform.axis_to_midi(1.0, m) == 0
    assert transform.axis_to_midi(-1.0, m) == 127


def test_custom_output_range_is_clamped():
    m = axis(minimum=10, maximum=20)
    assert transform.axis_to_midi(-1.0, m) == 10
    assert transform.axis_to_midi(1.0, m) == 20
    assert 10 <= transform.axis_to_midi(0.3, m) <= 20


@pytest.mark.parametrize("curve", ["linear", "soft", "exponential"])
def test_curves_preserve_bounds(curve):
    m = axis(curve=curve)
    assert transform.axis_to_midi(-1.0, m) == 0
    assert transform.axis_to_midi(1.0, m) == 127


def test_exponential_is_gentler_than_linear_near_center():
    base = transform.axis_to_midi(0.5, axis(curve="linear"))
    expo = transform.axis_to_midi(0.5, axis(curve="exponential"))
    # Exponential squares magnitude → closer to the centered midpoint (64).
    assert abs(expo - 64) < abs(base - 64)


def test_trigger_pipeline_is_unipolar():
    t = MidiMapping(control_id="left_trigger", mode="continuous")
    assert transform.trigger_to_midi(0.0, t) == 0
    assert transform.trigger_to_midi(1.0, t) == 127
    assert transform.trigger_to_midi(0.5, t) == 64


def test_button_value_uses_min_max():
    b = MidiMapping(control_id="button_a", mode="momentary", minimum=0, maximum=127)
    assert transform.button_to_midi(True, b) == 127
    assert transform.button_to_midi(False, b) == 0
