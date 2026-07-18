"""Informational panels: Live Input pill, Input Activity, System Info (PRD §12, §18, §19).

All are read-only visualizations of *controller* input (not MIDI). The lower-left panel
is titled exactly 'Input Activity' and there is no 'MIDI Thru' control.
"""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from app.controller import control_ids
from app.config import POLL_RATE_HZ
from app.state.store import StateStore

_LIVE_BARS = 7
_ACTIVITY_BARS = 40


class LiveInputPill:
    def __init__(self, store: StateStore) -> None:
        self._store = store
        self._html: ui.html | None = None
        self._last_markup: str | None = None

    def build(self) -> None:
        self._last_markup = self._markup(False, 0.0)
        self._html = ui.html(self._last_markup).classes("gm-live")

    def refresh(self) -> bool:
        if self._html is None:
            return False
        markup = self._markup(self._store.is_live(), self._store.activity_level())
        if markup == self._last_markup:
            return False
        self._html.set_content(markup)
        self._last_markup = markup
        return True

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
    def __init__(
        self,
        store: StateStore,
        *,
        on_select: Callable[[str], None],
        get_selected: Callable[[], str | None],
    ) -> None:
        self._store = store
        self._on_select = on_select
        self._get_selected = get_selected
        self._html: ui.html | None = None
        self._body: ui.element | None = None
        self._mode = "input"
        self._tabs: dict[str, ui.element] = {}
        self._output_rows: dict[str, ui.element] = {}
        self._output_fills: dict[str, ui.element] = {}
        self._output_values: dict[str, ui.label] = {}
        self._output_last_values: dict[str, int] = {}
        self._output_last_selected: str | None = None
        self._last_markup: str | None = None

    def build(self) -> None:
        with ui.element("div").classes("gm-card w-full").style("padding:14px 16px"):
            with ui.element("div").classes("gm-monitor-head"):
                ui.html('<div class="gm-card-title">Input Activity</div>')
                with ui.element("div").classes("gm-monitor-tabs"):
                    self._tab("input", "Input Activity")
                    self._tab("output", "Output Values")
            self._body = ui.element("div").classes("gm-monitor-body")
            self._render_body()

    def refresh(self) -> bool:
        if self._mode == "input" and self._html is not None:
            markup = self._markup()
            if markup == self._last_markup:
                return False
            self._html.set_content(markup)
            self._last_markup = markup
            return True
        elif self._mode == "output":
            return self._refresh_output_rows()
        return False

    def _tab(self, mode: str, label: str) -> None:
        tab = ui.element("button").classes("gm-monitor-tab").props("type=button")
        with tab:
            ui.label(label)
        tab.on("click", lambda _e, value=mode: self._set_mode(value))
        self._tabs[mode] = tab

    def _set_mode(self, mode: str) -> None:
        if mode == self._mode:
            return
        self._mode = mode
        self._render_body()
        self._refresh_tabs()
        self.refresh()

    def _refresh_tabs(self) -> None:
        for mode, tab in self._tabs.items():
            classes = ["gm-monitor-tab"]
            if mode == self._mode:
                classes.append("active")
            tab._classes = classes
            tab.update()

    def _render_body(self) -> None:
        if self._body is None:
            return
        self._body.clear()
        self._html = None
        self._output_rows.clear()
        self._output_fills.clear()
        self._output_values.clear()
        self._output_last_values.clear()
        self._output_last_selected = None
        self._last_markup = None
        with self._body:
            if self._mode == "input":
                self._last_markup = self._markup()
                self._html = ui.html(self._last_markup)
            else:
                self._build_output_values()
        self._refresh_tabs()

    def _build_output_values(self) -> None:
        with ui.element("div").classes("gm-output-values"):
            for control in control_ids.CONTROLS:
                row = ui.element("button").classes("gm-output-row").props("type=button")
                self._output_rows[control.control_id] = row
                row.on("click", lambda _e, cid=control.control_id: self._on_select(cid))
                with row:
                    ui.html(f'<span class="gm-output-name">{control.label}</span>')
                    with ui.element("div").classes(
                        "gm-output-track centered" if _output_is_centered(control) else "gm-output-track"
                    ):
                        ui.element("span").classes("gm-output-zero")
                        fill = ui.element("span").classes("gm-output-fill")
                        self._output_fills[control.control_id] = fill
                    value = ui.label("0").classes("gm-output-number")
                    self._output_values[control.control_id] = value
        self._refresh_output_rows()

    def _refresh_output_rows(self) -> bool:
        changed = False
        selected = self._get_selected()
        selection_changed = selected != self._output_last_selected
        for control in control_ids.CONTROLS:
            cid = control.control_id
            value = self._store.output_value(cid)
            row = self._output_rows.get(cid)
            fill = self._output_fills.get(cid)
            label = self._output_values.get(cid)
            value_changed = self._output_last_values.get(cid) != value
            if row is not None and selection_changed:
                classes = ["gm-output-row"]
                if cid == selected:
                    classes.append("selected")
                row._classes = classes
                row.update()
                changed = True
            if label is not None and value_changed:
                label.set_text(str(value))
                changed = True
            if fill is not None and value_changed:
                fill.style(replace=_output_fill_style(control, value))
                self._output_last_values[cid] = value
                changed = True
        self._output_last_selected = selected
        return changed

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


def _output_is_centered(control: control_ids.ControlDef) -> bool:
    return control.kind == "axis" or control.group == "dpad"


def _output_fill_style(control: control_ids.ControlDef, value: int) -> str:
    value = max(0, min(127, int(value)))
    if not _output_is_centered(control):
        width = (value / 127.0) * 100.0
        return f"left:0%; width:{width:.1f}%;"
    center = 50.0
    pct = (value / 127.0) * 100.0
    left = min(center, pct)
    width = abs(pct - center)
    return f"left:{left:.1f}%; width:{width:.1f}%;"


class SystemInfo:
    def __init__(self, store: StateStore, get_info: Callable[[], dict[str, str]]) -> None:
        self._store = store
        self._get_info = get_info
        self._html: ui.html | None = None
        self._last_markup: str | None = None

    def build(self) -> None:
        with ui.element("div").classes("gm-card w-full").style("padding:14px 16px"):
            ui.html('<div class="gm-card-title">System Info</div>')
            self._last_markup = self._markup()
            self._html = ui.html(self._last_markup)

    def refresh(self) -> bool:
        if self._html is None:
            return False
        markup = self._markup()
        if markup == self._last_markup:
            return False
        self._html.set_content(markup)
        self._last_markup = markup
        return True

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
