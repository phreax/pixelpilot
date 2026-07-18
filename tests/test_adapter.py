"""Unit tests for the main-loop controller polling adapter."""

from __future__ import annotations

from app.controller import adapter as adapter_mod
from app.controller.adapter import PollingControllerAdapter, Snapshot
from app.controller.events import ControllerEvent
from app.state.store import ConnectionState


class FakeBackend:
    def __init__(
        self,
        snapshots: list[Snapshot | None],
        *,
        connection: ConnectionState | None = None,
    ) -> None:
        self.snapshots = snapshots
        self.reconnects = 0
        self.closed = False
        self.connection = connection or ConnectionState(
            connected=True, controller_name="Fake Pad"
        )

    def poll(self) -> Snapshot | None:
        if not self.snapshots:
            return None
        return self.snapshots.pop(0)

    def describe(self) -> ConnectionState:
        return self.connection

    def reconnect(self) -> None:
        self.reconnects += 1

    def close(self) -> None:
        self.closed = True


def test_first_tick_reconnects_and_emits_button_edge():
    backend = FakeBackend([{"button_a": 1.0}])
    adapter = PollingControllerAdapter(backend)
    events: list[ControllerEvent] = []

    adapter.start(events.append)
    adapter.tick()

    assert backend.reconnects == 1
    assert [(event.control_id, event.pressed) for event in events] == [
        ("button_a", True)
    ]


def test_button_release_edge_is_emitted_on_later_tick():
    backend = FakeBackend([{"button_a": 1.0}, {"button_a": 0.0}])
    adapter = PollingControllerAdapter(backend)
    events: list[ControllerEvent] = []

    adapter.start(events.append)
    adapter.tick()
    adapter.tick()

    assert [(event.control_id, event.pressed) for event in events] == [
        ("button_a", True),
        ("button_a", False),
    ]


def test_disconnected_ticks_do_not_reconnect_every_time():
    backend = FakeBackend([None, None], connection=ConnectionState(connected=False))
    adapter = PollingControllerAdapter(backend)

    adapter.start(lambda event: None)
    adapter.tick()
    adapter.tick()

    assert backend.reconnects == 1


def test_connected_controller_without_snapshot_reports_connected():
    backend = FakeBackend(
        [None],
        connection=ConnectionState(connected=True, controller_name="Recognized Pad"),
    )
    states: list[ConnectionState] = []
    adapter = PollingControllerAdapter(backend, on_connection=states.append)

    adapter.start(lambda event: None)
    adapter.tick()

    assert [(state.connected, state.controller_name) for state in states] == [
        (True, "Recognized Pad")
    ]


def test_stop_closes_backend_and_disables_tick():
    backend = FakeBackend([{"button_a": 1.0}])
    adapter = PollingControllerAdapter(backend)
    events: list[ControllerEvent] = []

    adapter.start(events.append)
    adapter.stop()
    adapter.tick()

    assert backend.closed
    assert events == []


def test_held_dpad_emits_accelerating_repeat_press_events(monkeypatch):
    now = 10.0

    def fake_monotonic() -> float:
        return now

    monkeypatch.setattr(adapter_mod, "monotonic", fake_monotonic)
    backend = FakeBackend([
        {"dpad_up": 1.0},
        {"dpad_up": 1.0},
        {"dpad_up": 1.0},
    ])
    adapter = PollingControllerAdapter(backend)
    events: list[ControllerEvent] = []

    adapter.start(events.append)
    adapter.tick()
    now += 0.34
    adapter.tick()
    now += 0.02
    adapter.tick()

    assert [(event.control_id, event.pressed) for event in events] == [
        ("dpad_up", True),
        ("dpad_up", True),
    ]


def test_held_axis_emits_repeat_events(monkeypatch):
    now = 20.0

    def fake_monotonic() -> float:
        return now

    monkeypatch.setattr(adapter_mod, "monotonic", fake_monotonic)
    backend = FakeBackend([
        {"left_stick_x": 1.0},
        {"left_stick_x": 1.0},
        {"left_stick_x": 1.0},
    ])
    adapter = PollingControllerAdapter(backend)
    events: list[ControllerEvent] = []

    adapter.start(events.append)
    adapter.tick()
    now += 0.34
    adapter.tick()
    now += 0.02
    adapter.tick()

    assert [(event.control_id, event.value) for event in events] == [
        ("left_stick_x", 1.0),
        ("left_stick_x", 1.0),
    ]
