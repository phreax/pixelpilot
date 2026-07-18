"""Tests for the controller state bridge."""

from __future__ import annotations

import queue

from app.controller.events import ControllerEvent
from app.state.store import ConnectionState, StateStore


def test_full_event_queue_keeps_newest_event():
    store = StateStore()
    store._events = queue.Queue(maxsize=1)

    store.push_event(ControllerEvent("left_stick_x", "axis", -1.0))
    store.push_event(ControllerEvent("left_stick_x", "axis", 1.0))
    events = store.drain()

    assert [(event.control_id, event.value) for event in events] == [
        ("left_stick_x", 1.0)
    ]
    assert store.value("left_stick_x") == 1.0


def test_output_values_default_and_update():
    store = StateStore()

    assert store.output_value("left_stick_x") == 64
    assert store.output_value("button_a") == 0

    store.set_output_value("left_stick_x", 127)
    store.set_output_value("button_a", 200)

    assert store.output_value("left_stick_x") == 127
    assert store.output_value("button_a") == 127


def test_version_changes_only_when_observable_state_changes():
    store = StateStore()
    initial = store.version()

    store.set_connection(ConnectionState(connected=True, controller_name="8BitDo"))
    connected = store.version()
    store.set_connection(ConnectionState(connected=True, controller_name="8BitDo"))
    store.set_output_value("button_a", 127)
    output = store.version()
    store.set_output_value("button_a", 127)
    store.push_event(ControllerEvent("button_a", "button", 1.0, True))
    store.drain()

    assert connected == initial + 1
    assert output == connected + 1
    assert store.version() == output + 1
