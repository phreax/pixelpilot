"""Right 'Mapping' inspector: edit the selected control's MIDI mapping (PRD §13-15).

Edits mutate the live :class:`MidiMapping` and fire ``on_change`` so the engine updates
immediately and the profile auto-saves. Analog controls additionally expose dead zone,
invert, and curve. 'Learn MIDI' captures the next actuated gamepad control (learning
from the pad, not external MIDI hardware — see PRD §2 non-goal).
"""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from app.controller import control_ids
from app.profiles.models import MidiMapping, normalize_mapping

_CONTROL_OPTIONS = {c.control_id: c.label for c in control_ids.CONTROLS}


class MappingPanel:
    def __init__(
        self,
        *,
        get_mapping: Callable[[str], MidiMapping | None],
        on_change: Callable[[MidiMapping], None],
        on_select: Callable[[str], None],
        on_test: Callable[[MidiMapping], None],
        on_learn: Callable[[], None],
        on_reset: Callable[[str], None],
        on_delete: Callable[[str], None],
    ) -> None:
        self._get_mapping = get_mapping
        self._on_change = on_change
        self._on_select = on_select
        self._on_test = on_test
        self._on_learn = on_learn
        self._on_reset = on_reset
        self._on_delete = on_delete
        self._body: ui.column | None = None

    def build(self) -> None:
        self._body = ui.column().classes("w-full gap-4")

    def show(self, control_id: str | None) -> None:
        if self._body is None:
            return
        self._body.clear()
        with self._body:
            if control_id is None:
                ui.label("Select a control to edit its mapping.").classes("gm-label")
                return
            mapping = self._get_mapping(control_id)
            if mapping is None:
                ui.label("No mapping for this control.").classes("gm-label")
                return
            self._render(control_id, mapping)

    # --- Field rendering --------------------------------------------------------

    def _render(self, control_id: str, m: MidiMapping) -> None:
        control = control_ids.get_control(control_id)
        analog = control.kind in ("axis", "trigger")
        axis = control.kind == "axis"
        trigger = control.kind == "trigger"
        dpad = control.group == "dpad"

        # Control selector (dropdown with magenta dot).
        with ui.row().classes("items-center gap-2 w-full no-wrap"):
            ui.html('<div class="gm-dot gm-dot-magenta"></div>')
            ui.select(
                _CONTROL_OPTIONS, value=control_id,
                on_change=lambda e: self._on_select(e.value),
            ).props("outlined dense options-dense").classes("flex-grow")

        if axis:
            ui.select({"cc": "CC"}, value="cc", label="Message Type").props(
                "outlined dense"
            ).classes("w-full")
        else:
            self._segmented(m)

        self._stepper("Channel", m.channel, 1, 16, lambda v: self._set(m, "channel", int(v)))
        number_label = "Note Number" if m.message_type == "note" else "CC Number"
        self._stepper(number_label, m.number, 0, 127, lambda v: self._set(m, "number", int(v)))

        if axis:
            ui.select(
                {"momentary": "Momentary", "continuous": "Continuous"},
                value=m.mode,
                label="Mode",
                on_change=lambda e: self._set(m, "mode", e.value),
            ).props("outlined dense").classes("w-full")
        elif trigger or dpad:
            ui.select(
                {
                    "continuous": "Continuous",
                    "momentary": "Momentary",
                    "toggle": "Toggle",
                },
                value=m.mode,
                label="Mode",
                on_change=lambda e: self._set(m, "mode", e.value),
            ).props("outlined dense").classes("w-full")
        else:
            ui.select(
                {"momentary": "Momentary", "toggle": "Toggle"}, value=m.mode, label="Mode",
                on_change=lambda e: self._set(m, "mode", e.value),
            ).props("outlined dense").classes("w-full")

        self._stepper("Min Value", m.minimum, 0, 127, lambda v: self._set(m, "minimum", int(v)))
        self._stepper("Max Value", m.maximum, 0, 127, lambda v: self._set(m, "maximum", int(v)))

        if trigger:
            self._stepper(
                "Dead Zone", round(m.deadzone, 2), 0.0, 0.9,
                lambda v: self._set(m, "deadzone", float(v)), step=0.01,
            )
            ui.switch("Invert", value=m.invert,
                      on_change=lambda e: self._set(m, "invert", bool(e.value)))
        if axis:
            self._stepper(
                "Smoothing", round(m.smoothing, 2), 0.0, 0.95,
                lambda v: self._set(m, "smoothing", float(v)), step=0.01,
            )
        if analog:
            ui.select(
                {"linear": "Linear", "soft": "Soft", "exponential": "Exponential"},
                value=m.curve, label="Curve",
                on_change=lambda e: self._set(m, "curve", e.value),
            ).props("outlined dense").classes("w-full")

        # Actions.
        with ui.row().classes("items-center gap-2 w-full no-wrap"):
            ui.html('<button class="gm-primary">Learn MIDI</button>').on(
                "click", lambda _e: self._on_learn()
            )
            ui.html('<button class="gm-iconbtn">🗑</button>').on(
                "click", lambda _e, cid=control_id: self._on_delete(cid)
            )
        with ui.row().classes("items-center gap-3 w-full"):
            ui.button("Send test", on_click=lambda: self._on_test(m)).props("flat dense")
            ui.button("Reset", on_click=lambda: self._on_reset(control_id)).props("flat dense")

    def _segmented(self, m: MidiMapping) -> None:
        cc_active = "active" if m.message_type == "cc" else ""
        note_active = "active" if m.message_type == "note" else ""
        html = (
            f'<div class="gm-seg"><button class="{cc_active}" data-v="cc">CC</button>'
            f'<button class="{note_active}" data-v="note">Note</button></div>'
        )
        seg = ui.html(html).classes("w-full")
        seg.on("click", lambda e: self._toggle_type(m, e))

    def _toggle_type(self, m: MidiMapping, _event) -> None:
        m.message_type = "note" if m.message_type == "cc" else "cc"
        normalize_mapping(m)
        self._on_change(m)
        self.show(m.control_id)  # re-render label + segment state

    def _stepper(
        self, label: str, value: float, lo: float, hi: float,
        on_set: Callable[[float], None], step: float = 1.0,
    ) -> None:
        with ui.row().classes("items-center justify-between w-full no-wrap"):
            ui.label(label).classes("gm-label")
            ui.number(
                value=value, min=lo, max=hi, step=step,
                on_change=lambda e: on_set(e.value if e.value is not None else lo),
            ).props("outlined dense").classes("gm-stepper").style("width:120px")

    def _set(self, m: MidiMapping, attr: str, value) -> None:
        setattr(m, attr, value)
        normalize_mapping(m)
        self._on_change(m)
        if attr in {"message_type", "mode"}:
            self.show(m.control_id)
