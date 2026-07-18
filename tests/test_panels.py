"""Tests for monitor panel helpers."""

from __future__ import annotations

from app.state.store import ConnectionState, StateStore
from app.controller import control_ids
from app.ui.panels import LiveInputPill, SystemInfo, _output_fill_style


class DummyHtml:
    def __init__(self) -> None:
        self.contents: list[str] = []

    def set_content(self, markup: str) -> None:
        self.contents.append(markup)


def test_centered_output_fill_style_extends_from_midpoint():
    style = _output_fill_style(control_ids.get_control("left_stick_x"), 127)

    assert style == "left:50.0%; width:50.0%;"


def test_unipolar_output_fill_style_extends_from_zero():
    style = _output_fill_style(control_ids.get_control("button_a"), 64)

    assert style == "left:0%; width:50.4%;"


def test_live_input_pill_skips_unchanged_markup():
    store = StateStore()
    pill = LiveInputPill(store)
    html = DummyHtml()
    pill._html = html

    first = pill.refresh()
    second = pill.refresh()

    assert first is True
    assert second is False
    assert len(html.contents) == 1


def test_system_info_skips_unchanged_markup():
    store = StateStore()
    store.set_connection(ConnectionState(connected=True, controller_name="8BitDo"))
    panel = SystemInfo(store, lambda: SystemInfo.default_info(store, "macos", "RtMidi"))
    html = DummyHtml()
    panel._html = html

    first = panel.refresh()
    second = panel.refresh()

    assert first is True
    assert second is False
    assert len(html.contents) == 1
