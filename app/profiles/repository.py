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
    return normalize_profile(profile)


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
    return load_profile(profile.name, profiles_dir)


def _readable_json(path: Path) -> bool:
    try:
        json.loads(path.read_text(encoding="utf-8"))
        return True
    except (OSError, ValueError):
        return False
