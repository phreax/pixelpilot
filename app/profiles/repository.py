"""Profile persistence: atomic JSON reads/writes with graceful recovery (PRD §21, §27).

A missing/corrupt profile falls back to defaults rather than crashing; the bad file
is preserved for inspection. Any control missing from a loaded profile is backfilled
with its factory default so the app always has a complete mapping set.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from app.config import PROFILES_DIR
from app.controller import control_ids
from app.profiles.defaults import default_mapping, default_profile
from app.profiles.models import Profile, normalize_profile

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]")


def _slug(name: str) -> str:
    return _SAFE_NAME.sub("_", name).strip() or "profile"


def profile_path(name: str, profiles_dir: Path = PROFILES_DIR) -> Path:
    return Path(profiles_dir) / f"{_slug(name)}.json"


def _backfill(profile: Profile) -> Profile:
    """Ensure every known control has a mapping."""
    for cid in control_ids.CONTROL_IDS:
        profile.mappings.setdefault(cid, default_mapping(cid))
    _upgrade_legacy_axis_defaults(profile)
    _upgrade_legacy_dpad_defaults(profile)
    return normalize_profile(profile)


def _upgrade_legacy_axis_defaults(profile: Profile) -> None:
    """Rename old factory stick absolute mode from continuous to momentary."""
    for cid in control_ids.CONTROL_IDS:
        control = control_ids.get_control(cid)
        if control.kind != "axis":
            continue
        mapping = profile.mappings.get(cid)
        if mapping is None:
            continue
        if (
            mapping.message_type == "cc"
            and mapping.channel == 1
            and mapping.number == control.default_cc
            and mapping.mode == "continuous"
            and mapping.minimum == 0
            and mapping.maximum == 127
            and mapping.enabled
        ):
            mapping.mode = "momentary"
        default = default_mapping(cid)
        if (
            mapping.message_type == "cc"
            and mapping.channel == 1
            and mapping.number == control.default_cc
            and mapping.minimum == 0
            and mapping.maximum == 127
            and mapping.enabled
            and mapping.smoothing == 0.0
        ):
            mapping.smoothing = default.smoothing


def _upgrade_legacy_dpad_defaults(profile: Profile) -> None:
    """Move old factory D-pad button mappings to the linked continuous defaults.

    This only changes mappings that still look exactly like the original factory
    defaults, so explicit user remaps keep their chosen mode and CC number.
    """
    for cid in control_ids.DPAD_DIRECTIONS:
        mapping = profile.mappings.get(cid)
        if mapping is None:
            continue
        control = control_ids.get_control(cid)
        if (
            mapping.message_type == "cc"
            and mapping.channel == 1
            and mapping.number == control.default_cc
            and mapping.mode == "momentary"
            and mapping.minimum == 0
            and mapping.maximum == 127
            and mapping.enabled
        ):
            profile.mappings[cid] = default_mapping(cid)


def save_profile(profile: Profile, profiles_dir: Path = PROFILES_DIR) -> Path:
    """Atomically write ``profile`` to disk and return its path (PRD §21)."""
    path = profile_path(profile.name, profiles_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(profile.to_dict(), indent=2) + "\n"

    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return path


def load_profile(name: str, profiles_dir: Path = PROFILES_DIR) -> Profile:
    """Load a profile by name, falling back to defaults on any problem."""
    path = profile_path(name, profiles_dir)
    if not path.exists():
        return _backfill(default_profile(name))
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("profile root must be a JSON object")
    except (OSError, ValueError):
        return _backfill(default_profile(name))
    return _backfill(Profile.from_dict(data))


def list_profiles(profiles_dir: Path = PROFILES_DIR) -> list[str]:
    """Return known profile names, always including Default."""
    directory = Path(profiles_dir)
    names = {
        json.loads(p.read_text(encoding="utf-8")).get("profile_name", p.stem)
        for p in directory.glob("*.json")
        if p.is_file() and _readable_json(p)
    } if directory.exists() else set()
    names.add(default_profile().name)
    return sorted(names)


def delete_profile(name: str, profiles_dir: Path = PROFILES_DIR) -> None:
    profile_path(name, profiles_dir).unlink(missing_ok=True)


def ensure_default_profile(profiles_dir: Path = PROFILES_DIR) -> Profile:
    """Create the Default profile on disk if absent and return it."""
    profile = default_profile()
    path = profile_path(profile.name, profiles_dir)
    if not path.exists():
        save_profile(profile, profiles_dir)
    loaded = load_profile(profile.name, profiles_dir)
    try:
        existing = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        existing = None
    if loaded.to_dict() != existing:
        save_profile(loaded, profiles_dir)
    return loaded


def _readable_json(path: Path) -> bool:
    try:
        json.loads(path.read_text(encoding="utf-8"))
        return True
    except (OSError, ValueError):
        return False
