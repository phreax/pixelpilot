"""Central static configuration — the one place for paths, defaults, and colors.

Constants only, no I/O. Stores and engines read these; they own all file access.
This keeps configuration and side-effects cleanly separated (see aidd-stack).
"""

from __future__ import annotations

from pathlib import Path

# --- Filesystem -----------------------------------------------------------------

APP_NAME = "PixelPilot"

# The app creates its own virtual MIDI source with this name; other software
# (MadMapper, Resolume, Ableton, …) subscribes to it as a MIDI input (PRD §33).
VIRTUAL_PORT_FALLBACK_CONTROLLER = "Controller"
VIRTUAL_PORT_NAME = f"{APP_NAME} {VIRTUAL_PORT_FALLBACK_CONTROLLER}"


def virtual_port_name(controller_name: str | None) -> str:
    name = (controller_name or "").strip() or VIRTUAL_PORT_FALLBACK_CONTROLLER
    return f"{APP_NAME} {name}"

# Bundled, read-only assets shipped with the app (PRD §5).
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

# User data lives outside the repo so profiles survive reinstalls (PRD §21).
USER_DATA_DIR = Path.home() / ".pixelpilot"
PROFILES_DIR = USER_DATA_DIR / "profiles"
SETTINGS_PATH = USER_DATA_DIR / "settings.json"

PROFILE_SCHEMA_VERSION = 1

# --- App settings (device-level, not per-profile) -------------------------------

# Backend selection: "auto" tries real hardware, "mock" forces the synthetic device
# (handy for UI work without a controller). Overridable via GAMEPAD_BACKEND env var.
DEFAULT_SETTINGS = {
    "theme": "system",          # system | light | dark
    "midi_output": None,        # remembered port name (PRD §9)
    "active_profile": "Default",
    "controller_backend": "auto",
    "reduced_motion": False,    # PRD §28
    "debug": False,             # verbose logging + numeric tooltips (PRD §30)
}

THEME_OPTIONS = (("system", "System"), ("light", "Light"), ("dark", "Dark"))

# --- Input / timing (PRD §15, §24, §29) -----------------------------------------

POLL_RATE_HZ = 250          # controller polling target
UI_REFRESH_HZ = 60          # twin/activity redraw target
AXIS_MAX_MSGS_PER_SEC = 120  # per-axis MIDI throttle
DEFAULT_DEADZONE = 0.12
DEFAULT_AXIS_SMOOTHING = 0.62  # 0=raw, closer to 1=heavier stick smoothing
AXIS_RATE_LIMIT_BYPASS_STEPS = 8  # keep fast intentional stick moves responsive
AXIS_REPEAT_THRESHOLD = 0.18
AXIS_CONTINUOUS_STEP = 1
DPAD_REPEAT_INITIAL_DELAY_SEC = 0.35
DPAD_REPEAT_INITIAL_INTERVAL_SEC = 0.16
DPAD_REPEAT_MIN_INTERVAL_SEC = 0.045
DPAD_REPEAT_ACCELERATION = 0.88
DPAD_CONTINUOUS_STEP = 1

# --- Colors (PRD §7) — single source for CSS custom properties ------------------

COLORS = {
    "purple_600": "#6D35E8",
    "purple_500": "#7C4DFF",
    "purple_100": "#EEE8FF",
    "magenta_500": "#F03BD3",
    "magenta_400": "#FF54D8",
    "magenta_overlay": "rgba(240, 59, 211, 0.38)",
    "green": "#27C668",
    "amber": "#F4B740",
    "red": "#E65454",
}

LIGHT_THEME = {
    "app_bg": "#F5F6F8",
    "top_bar": "#FFFFFF",
    "card_bg": "#FFFFFF",
    "surface": "#FAFAFC",
    "text": "#171821",
    "text_secondary": "#696B78",
    "border": "#E5E6EC",
    "disabled": "#B7B9C4",
    "shadow": "0 8px 24px rgba(20, 22, 32, 0.08)",
    "controller_image": "gamepad-stylized-light.png",
}

DARK_THEME = {
    "app_bg": "#111218",
    "top_bar": "#171820",
    "card_bg": "#1B1C25",
    "surface": "#22232D",
    "text": "#F5F5F8",
    "text_secondary": "#A6A8B5",
    "border": "#30313D",
    "disabled": "#626472",
    "shadow": "0 10px 30px rgba(0, 0, 0, 0.28)",
    "controller_image": "gamepad-stylized-dark.png",
}

ICON_ASSET = "gamepad-icon-transparent.png"

# --- Window (PRD §8) ------------------------------------------------------------

WINDOW_WIDTH = 1440
WINDOW_HEIGHT = 960
MIN_WINDOW_WIDTH = 1100
MIN_WINDOW_HEIGHT = 720
