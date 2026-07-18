"""Tests for non-blocking MIDI dispatch."""

from __future__ import annotations

import queue

from app.controller.events import ControllerEvent
from app.midi.dispatcher import MidiDispatcher


class FakeEngine:
    def __init__(self) -> None:
        self.events: list[ControllerEvent] = []

    def handle_event(self, event: ControllerEvent) -> None:
        self.events.append(event)

    def tick(self) -> None:
        pass


def test_dispatcher_preserves_ordered_axis_values():
    engine = FakeEngine()
    dispatcher = MidiDispatcher(engine)  # type: ignore[arg-type]
    dispatcher.start()

    dispatcher.handle_event(ControllerEvent("left_stick_x", "axis", 0.1))
    dispatcher.handle_event(ControllerEvent("left_stick_x", "axis", 0.4))
    dispatcher.handle_event(ControllerEvent("left_stick_y", "axis", -0.5))
    dispatcher.handle_event(ControllerEvent("left_stick_x", "axis", 0.9))
    dispatcher.close()

    assert [(event.control_id, event.value) for event in engine.events] == [
        ("left_stick_x", 0.1),
        ("left_stick_x", 0.4),
        ("left_stick_y", -0.5),
        ("left_stick_x", 0.9),
    ]


def test_full_dispatch_queue_keeps_newest_event():
    engine = FakeEngine()
    dispatcher = MidiDispatcher(engine, maxsize=1)  # type: ignore[arg-type]
    dispatcher._events = queue.Queue(maxsize=1)

    dispatcher.handle_event(ControllerEvent("left_stick_x", "axis", 0.1))
    dispatcher.handle_event(ControllerEvent("left_stick_x", "axis", 0.9))

    event = dispatcher._events.get_nowait()
    assert isinstance(event, ControllerEvent)
    assert (event.control_id, event.value) == ("left_stick_x", 0.9)
