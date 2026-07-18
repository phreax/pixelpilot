"""Tests for mapping/profile (de)serialization and the default map (epic tasks 2-3)."""

from __future__ import annotations

from app.controller import control_ids
from app.profiles.defaults import default_mapping, default_profile
from app.profiles.models import MidiMapping, Profile


def test_default_profile_covers_every_control():
    profile = default_profile()
    assert set(profile.mappings) == set(control_ids.CONTROL_IDS)


def test_default_cc_numbers_match_registry_except_linked_dpad_pairs():
    profile = default_profile()
    for cid, control in control_ids.CONTROLS_BY_ID.items():
        if cid in {"dpad_down", "dpad_right"}:
            continue
        assert profile.mappings[cid].number == control.default_cc
        assert profile.mappings[cid].channel == 1
    assert profile.mappings["dpad_down"].number == profile.mappings["dpad_up"].number
    assert profile.mappings["dpad_right"].number == profile.mappings["dpad_left"].number


def test_analog_defaults_to_continuous_digital_to_momentary():
    assert default_mapping("left_stick_x").mode == "momentary"
    assert default_mapping("left_stick_x").smoothing > 0
    assert default_mapping("left_trigger").mode == "continuous"
    assert default_mapping("dpad_up").mode == "continuous"
    assert default_mapping("button_a").mode == "momentary"


def test_mapping_roundtrips_through_dict():
    m = MidiMapping("button_a", "note", channel=5, number=60, mode="toggle")
    restored = MidiMapping.from_dict("button_a", m.to_dict())
    assert restored == m


def test_control_id_stored_as_key_not_in_body():
    assert "control_id" not in default_mapping("button_a").to_dict()


def test_from_dict_ignores_unknown_and_backfills_missing():
    m = MidiMapping.from_dict("button_a", {"channel": 9, "bogus": 123})
    assert m.channel == 9
    assert m.number == 0  # missing → default


def test_profile_from_dict_drops_unknown_controls():
    data = {
        "profile_name": "P",
        "mappings": {"button_a": {"channel": 2}, "not_a_control": {"channel": 3}},
    }
    profile = Profile.from_dict(data)
    assert "button_a" in profile.mappings
    assert "not_a_control" not in profile.mappings


def test_axis_mapping_from_dict_normalizes_to_momentary_or_continuous_cc():
    mapping = MidiMapping.from_dict(
        "left_stick_x",
        {"message_type": "note", "mode": "toggle", "number": 60},
    )

    assert mapping.message_type == "cc"
    assert mapping.mode == "momentary"

    continuous = MidiMapping.from_dict(
        "left_stick_x",
        {"message_type": "note", "mode": "continuous", "number": 60},
    )
    assert continuous.message_type == "cc"
    assert continuous.mode == "continuous"


def test_trigger_mapping_from_dict_preserves_button_modes():
    mapping = MidiMapping.from_dict(
        "left_trigger",
        {"message_type": "note", "mode": "toggle", "number": 60},
    )

    assert mapping.message_type == "note"
    assert mapping.mode == "toggle"


def test_dpad_continuous_mapping_from_dict_normalizes_to_cc():
    mapping = MidiMapping.from_dict(
        "dpad_up",
        {"message_type": "note", "mode": "continuous", "number": 60},
    )

    assert mapping.message_type == "cc"
    assert mapping.mode == "continuous"
