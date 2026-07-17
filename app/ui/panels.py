"""Informational panels: Live Input pill, Input Activity, System Info (PRD §12, §18, §19).

All are read-only visualizations of *controller* input (not MIDI). The lower-left panel
is titled exactly 'Input Activity' and there is no 'MIDI Thru' control.
"""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from app.config import POLL_RATE_HZ
from app.state.store import StateStore

_LIVE_BARS = 7
_ACTIVITY_BARS = 40


class LiveInputPill:
    def __init__(self, store: StateStore) -> None:
        self._store = store
        self._html: ui.html | None = None

    def build(self) -> None:
        self._html = ui.html(self._markup(False, 0.0)).classes("gm-live")

    def refresh(self) -> None:
        if self._html is not None:
            self._html.set_content(self._markup(self._store.is_live(), self._store.activity_level()))

    @staticmethod
    def _markup(live: bool, level: float) -> str:
        dot = "gm-dot-green" if live else "gm-dot-red"
        lit = round(level * _LIVE_BARS)
        bars = "".join(
            f'<span class="{"on" if i < lit else ""}"></span>' for i in range(_LIVE_BARS)
        )
        return (
            f'<div class="gm-dot {dot}"></div><span>Live Input</span>'
            f'<div class="gm-live-bars">{bars}</div>'
        )


class InputActivity:
    def __init__(self, store: StateStore) -> None:
        self._store = store
        self._html: ui.html | None = None

    def build(self) -> None:
        with ui.element("div").classes("gm-card w-full").style("padding:14px 16px"):
            ui.html('<div class="gm-card-title">Input Activity</div>')
            self._html = ui.html(self._markup())

    def refresh(self) -> None:
        if self._html is not None:
            self._html.set_content(self._markup())

    def _markup(self) -> str:
        series = self._store.activity_series()
        # Downsample to a fixed number of bars (newest on the right).
        bars: list[float] = []
        if series:
            step = max(1, len(series) // _ACTIVITY_BARS)
            bars = [max(series[i:i + step], default=0.0) for i in range(0, len(series), step)]
        bars = ([0.0] * _ACTIVITY_BARS + bars)[-_ACTIVITY_BARS:]
        spans = "".join(
            f'<span class="{"hot" if v > 0.15 else ""}" style="height:{max(3, v * 100):.0f}%"></span>'
            for v in bars
        )
        return f'<div class="gm-activity">{spans}</div>'


class SystemInfo:
    def __init__(self, store: StateStore, get_info: Callable[[], dict[str, str]]) -> None:
        self._store = store
        self._get_info = get_info
        self._html: ui.html | None = None

    def build(self) -> None:
        with ui.element("div").classes("gm-card w-full").style("padding:14px 16px"):
            ui.html('<div class="gm-card-title">System Info</div>')
            self._html = ui.html(self._markup())

    def refresh(self) -> None:
        if self._html is not None:
            self._html.set_content(self._markup())

    def _markup(self) -> str:
        info = self._get_info()
        rows = []
        for label, value in info.items():
            rows.append(
                '<div style="display:flex;align-items:center;gap:10px;margin:6px 0;">'
                '<span class="gm-dot gm-dot-green"></span>'
                f'<span class="gm-label" style="color:var(--text)">{label}: {value}</span></div>'
            )
        return "".join(rows)

    @staticmethod
    def default_info(store: StateStore, backend: str, midi_backend: str) -> dict[str, str]:
        conn = store.connection()
        return {
            "Polling": f"{POLL_RATE_HZ} Hz",
            "Controller Backend": conn.controller_name or ("Connected" if conn.connected else "—"),
            "Input Source": backend,
            "MIDI Backend": midi_backend,
        }
