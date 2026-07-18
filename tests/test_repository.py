"""Tests for atomic, recoverable profile persistence (epic task 4, PRD §21, §27)."""

from __future__ import annotations

from app.profiles.defaults import default_profile
from app.profiles.models import MidiMapping
from app.profiles.repository import (
    delete_profile,
    ensure_default_profile,
    list_profiles,
    load_profile,
    profile_path,
    save_profile,
)


def test_save_then_load_roundtrips(tmp_path):
    profile = default_profile("Live Set")
    profile.mappings["button_a"] = MidiMapping("button_a", "note", channel=3, number=60)
    save_profile(profile, tmp_path)

    loaded = load_profile("Live Set", tmp_path)
    assert loaded.name == "Live Set"
    assert loaded.mappings["button_a"].message_type == "note"
    assert loaded.mappings["button_a"].number == 60


def test_missing_profile_falls_back_to_defaults(tmp_path):
    loaded = load_profile("Nope", tmp_path)
    assert loaded.mappings["left_stick_x"].number == 16  # default map intact


def test_corrupt_profile_recovers_and_preserves_file(tmp_path):
    from app.profiles.repository import profile_path

    path = profile_path("Broken", tmp_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{ not valid json ", encoding="utf-8")

    loaded = load_profile("Broken", tmp_path)
    assert set(loaded.mappings)  # got a full default set
    assert path.exists()  # bad file preserved for inspection


def test_loaded_profile_is_backfilled(tmp_path):
    path = profile_path("Sparse", tmp_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"profile_name": "Sparse", "mappings": {}}', encoding="utf-8")

    loaded = load_profile("Sparse", tmp_path)
    assert set(loaded.mappings) == set(default_profile().mappings)


def test_list_and_delete(tmp_path):
    save_profile(default_profile("A"), tmp_path)
    save_profile(default_profile("B"), tmp_path)
    names = list_profiles(tmp_path)
    assert {"A", "B", "Default"}.issubset(set(names))

    delete_profile("A", tmp_path)
    assert "A" not in list_profiles(tmp_path)


def test_load_profile_upgrades_legacy_factory_dpad_mappings(tmp_path):
    legacy = default_profile("Legacy")
    for cid in ("dpad_up", "dpad_down", "dpad_left", "dpad_right"):
        mapping = legacy.mappings[cid]
        control_default = {
            "dpad_up": 24,
            "dpad_down": 25,
            "dpad_left": 26,
            "dpad_right": 27,
        }[cid]
        mapping.mode = "momentary"
        mapping.number = control_default
    save_profile(legacy, tmp_path)

    loaded = load_profile("Legacy", tmp_path)

    assert loaded.mappings["dpad_up"].mode == "continuous"
    assert loaded.mappings["dpad_down"].mode == "continuous"
    assert loaded.mappings["dpad_up"].number == loaded.mappings["dpad_down"].number == 24
    assert loaded.mappings["dpad_left"].number == loaded.mappings["dpad_right"].number == 26


def test_load_profile_preserves_custom_dpad_momentary_mapping(tmp_path):
    profile = default_profile("Custom")
    profile.mappings["dpad_up"] = MidiMapping(
        "dpad_up", "cc", channel=2, number=70, mode="momentary"
    )
    save_profile(profile, tmp_path)

    loaded = load_profile("Custom", tmp_path)

    assert loaded.mappings["dpad_up"].mode == "momentary"
    assert loaded.mappings["dpad_up"].channel == 2
    assert loaded.mappings["dpad_up"].number == 70


def test_ensure_default_profile_persists_legacy_dpad_upgrade(tmp_path):
    legacy = default_profile()
    legacy.mappings["dpad_down"].mode = "momentary"
    legacy.mappings["dpad_down"].number = 25
    save_profile(legacy, tmp_path)

    loaded = ensure_default_profile(tmp_path)
    reloaded = load_profile("Default", tmp_path)

    assert loaded.mappings["dpad_down"].mode == "continuous"
    assert reloaded.mappings["dpad_down"].mode == "continuous"
    assert reloaded.mappings["dpad_down"].number == 24


def test_load_profile_renames_legacy_axis_absolute_mode(tmp_path):
    legacy = default_profile("Legacy Axis")
    legacy.mappings["left_stick_x"].mode = "continuous"
    legacy.mappings["left_stick_x"].smoothing = 0.0
    save_profile(legacy, tmp_path)

    loaded = load_profile("Legacy Axis", tmp_path)

    assert loaded.mappings["left_stick_x"].mode == "momentary"
    assert loaded.mappings["left_stick_x"].smoothing > 0
