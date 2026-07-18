"""Left 'Controls' panel: scrollable list of normalized controls (PRD §10).

Selecting a row opens the control in the inspector; the selected row gets a purple
tint and live input briefly flashes the row magenta. List and twin selection stay in
sync because both call the same ``on_select``.
"""

from __future__ import annotations

from collections.abc import Callable
import json

from nicegui import ui

from app.controller import control_ids
from app.state.store import StateStore

_BADGES = {
    "left_stick_x": "Lx", "left_stick_y": "Ly", "right_stick_x": "Rx", "right_stick_y": "Ry",
    "left_stick_press": "L3", "right_stick_press": "R3",
    "button_a": "A", "button_b": "B", "button_x": "X", "button_y": "Y",
    "dpad_up": "▲", "dpad_down": "▼", "dpad_left": "◀", "dpad_right": "▶",
    "left_shoulder": "L1", "right_shoulder": "R1",
    "left_trigger": "L2", "right_trigger": "R2",
    "button_minus": "–", "button_plus": "+", "button_home": "⌂",
    "button_utility_1": "U1", "button_utility_2": "U2",
}


class ControlsList:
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
        self._rows: dict[str, ui.element] = {}
        self._last_classes: dict[str, list[str]] = {}

    def build(self) -> None:
        with ui.column().classes("w-full gap-1"):
            for control in control_ids.CONTROLS:
                self._row(control)

    def _row(self, control: control_ids.ControlDef) -> None:
        name, _, sub = control.label.partition("—")
        with ui.element("div").classes("gm-control-row").props(
            f"data-control-id={control.control_id}"
        ) as row:
            self._rows[control.control_id] = row
            ui.html(f'<div class="gm-badge">{_BADGES.get(control.control_id, "•")}</div>')
            with ui.column().classes("gap-0"):
                ui.html(f'<div class="gm-control-name">{name.strip()}</div>')
                if sub.strip():
                    ui.html(f'<div class="gm-control-sub">{sub.strip()}</div>')
        row.on("click", lambda _e, cid=control.control_id: self._on_select(cid))

    def refresh(self) -> bool:
        changed = False
        selected = self._get_selected()
        for cid, row in self._rows.items():
            classes = "gm-control-row"
            if cid == selected:
                classes += " selected"
            if self._store.is_pressed(cid):
                classes += " flash"
            class_list = classes.split()
            if self._last_classes.get(cid) != class_list:
                row._classes = class_list
                row.update()
                self._last_classes[cid] = class_list
                changed = True
        return changed

    def scroll_to(self, control_id: str) -> None:
        if control_id not in self._rows:
            return
        selector = f'[data-control-id="{control_id}"]'
        ui.run_javascript(
            "document.querySelector("
            f"{json.dumps(selector)}"
            ")?.scrollIntoView({behavior:'smooth', block:'center', inline:'nearest'});"
        )
