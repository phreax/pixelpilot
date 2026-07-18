"""Regression tests for idle UI rendering behavior."""

from __future__ import annotations

from app.state.store import ConnectionState, StateStore
from app.ui.app_shell import GamepadMapperUI
from app.ui.controller_twin import ControllerTwin


class DummyHtml:
    def __init__(self) -> None:
        self.contents: list[str] = []

    def set_content(self, markup: str) -> None:
        self.contents.append(markup)


class DummyElement:
    def __init__(self) -> None:
        self._classes: list[str] = []
        self.update_count = 0

    def update(self) -> None:
        self.update_count += 1


class RefreshProbe:
    def __init__(self, result: bool = False) -> None:
        self.result = result
        self.calls = 0

    def refresh(self, *_args) -> bool:
        self.calls += 1
        return self.result


class StoreStub:
    def __init__(self, events: list | None = None) -> None:
        self.events = events or []
        self.connection_state = ConnectionState(connected=True, controller_name="8BitDo")

    def drain(self) -> list:
        return list(self.events)

    def connection(self) -> ConnectionState:
        return self.connection_state

    def is_live(self) -> bool:
        return False

    def version(self) -> int:
        return 0

    def activity_series(self) -> list[float]:
        return []


def test_controller_twin_skips_unchanged_svg_and_stage_classes():
    store = StateStore()
    twin = ControllerTwin(
        store,
        on_select=lambda _cid: None,
        get_selected=lambda: "button_a",
        get_map_mode=lambda: False,
    )
    twin._stage = DummyElement()
    twin._overlay = DummyHtml()

    first = twin.refresh(connected=True)
    second = twin.refresh(connected=True)

    assert first is True
    assert second is False
    assert twin._stage.update_count == 1
    assert len(twin._overlay.contents) == 1


def test_shell_tick_skips_component_refresh_when_state_is_idle():
    shell = GamepadMapperUI.__new__(GamepadMapperUI)
    shell._store = StoreStub()
    shell._learning = False
    shell._twin = RefreshProbe()
    shell._controls = RefreshProbe()
    shell._live = RefreshProbe()
    shell._activity = RefreshProbe()
    shell._sysinfo = RefreshProbe()
    shell._conn_pill = DummyHtml()
    shell._selected = "button_a"
    shell._map_mode = False
    shell._last_conn_markup = shell._conn_markup(shell._store.connection())
    shell._last_tick_signature = shell._render_signature(shell._store.connection())

    changed = shell._tick()

    assert changed is False
    assert shell._twin.calls == 0
    assert shell._controls.calls == 0
    assert shell._live.calls == 0
    assert shell._activity.calls == 0
    assert shell._sysinfo.calls == 0
    assert shell._conn_pill.contents == []
