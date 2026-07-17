"""Tests for mapping/profile (de)serialization and the default map (epic tasks 2-3)."""

from __future__ import annotations

from app.controller import control_ids
from app.profiles.defaults import default_mapping, default_profile
from app.profiles.models import MidiMapping, Profile


def test_default_profile_covers_every_control():
    profile = default_profile()
    assert set(profile.mappings) == set(control_ids.CONTROL_IDS)


def test_default_cc_numbers_match_registry():
    profile = default_profile()
    for cid, control in control_ids.CONTROLS_BY_ID.items():
        assert profile.mappings[cid].number == control.default_cc
        assert profile.mappings[cid].channel == 1


def test_analog_defaults_to_continuous_digital_to_momentary():
    assert default_mapping("left_stick_x").mode == "continuous"
    assert default_mapping("left_trigger").mode == "continuous"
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


def test_axis_mapping_from_dict_normalizes_to_continuous_cc():
    mapping = MidiMapping.from_dict(
        "left_stick_x",
        {"message_type": "note", "mode": "toggle", "number": 60},
    )

    assert mapping.message_type == "cc"
    assert mapping.mode == "continuous"


def test_trigger_mapping_from_dict_preserves_button_modes():
    mapping = MidiMapping.from_dict(
        "left_trigger",
        {"message_type": "note", "mode": "toggle", "number": 60},
    )

    assert mapping.message_type == "note"
    assert mapping.mode == "toggle"
