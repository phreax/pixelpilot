"""Load/persist device-level app settings as JSON, with safe defaults (PRD §26, §27).

Pure functions over an explicit path (adapted from lovepong's settings_store) so the
store carries no hidden global state and is easy to test. A missing or corrupt file
falls back to defaults and is rewritten — the app never crashes on first run.
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.config import DEFAULT_SETTINGS, SETTINGS_PATH


def default_settings() -> dict[str, Any]:
    return deepcopy(DEFAULT_SETTINGS)


def save_settings(settings: dict[str, Any], path: Path = SETTINGS_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def load_settings(path: Path = SETTINGS_PATH) -> dict[str, Any]:
    """Return settings merged over defaults; unknown keys dropped, missing backfilled."""
    path = Path(path)
    if not path.exists():
        settings = default_settings()
        save_settings(settings, path)
        return settings
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(stored, dict):
            raise ValueError("settings root must be a JSON object")
    except (OSError, ValueError):
        return default_settings()
    settings = default_settings()
    settings.update({key: stored[key] for key in settings if key in stored})
    return settings


def update_setting(key: str, value: Any, path: Path = SETTINGS_PATH) -> dict[str, Any]:
    settings = load_settings(path)
    settings[key] = value
    save_settings(settings, path)
    return settings
