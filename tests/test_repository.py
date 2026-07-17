"""Tests for atomic, recoverable profile persistence (epic task 4, PRD §21, §27)."""

from __future__ import annotations

from app.profiles.defaults import default_profile
from app.profiles.models import MidiMapping
from app.profiles.repository import (
    delete_profile,
    list_profiles,
    load_profile,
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
    from app.profiles.repository import profile_path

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
