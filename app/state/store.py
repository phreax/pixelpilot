"""Thread-safe controller state store (PRD §20, §24 state bridge).

Controller events arrive from the input polling timer; the render timer reads current
values to paint the twin. The store owns a bounded event queue that the UI drains on a
timer, keeping raw input off the render path and avoiding full-page rerenders per event.
"""

from __future__ import annotations

import queue
import threading
from collections import deque
from dataclasses import dataclass, field
from time import monotonic

from app.controller.control_ids import STICKS
from app.controller.events import ControllerEvent

_ACTIVITY_SECONDS = 8.0  # rolling history window (PRD §18)


@dataclass(slots=True)
class ConnectionState:
    connected: bool = False
    controller_name: str | None = None
    battery_level: float | None = None


class StateStore:
    def __init__(self, activity_samples: int = 240) -> None:
        self._lock = threading.Lock()
        self._events: queue.Queue[ControllerEvent] = queue.Queue(maxsize=4096)
        self._values: dict[str, float] = {}
        self._output_values: dict[str, int] = {}
        self._pressed: dict[str, bool] = {}
        self._connection = ConnectionState()
        self._activity: deque[tuple[float, float]] = deque(maxlen=activity_samples)
        self._last_event_at = 0.0
        self._version = 0

    # --- Producer side (input poll timer) --------------------------------------

    def push_event(self, event: ControllerEvent) -> None:
        """Enqueue an event from the polling timer, preserving the newest input."""
        try:
            self._events.put_nowait(event)
        except queue.Full:
            try:
                self._events.get_nowait()
                self._events.put_nowait(event)
            except queue.Empty:
                pass

    def set_connection(self, state: ConnectionState) -> None:
        with self._lock:
            if state != self._connection:
                self._version += 1
            self._connection = state

    def set_output_value(self, control_id: str, value: int) -> None:
        value = max(0, min(127, int(value)))
        with self._lock:
            if self._output_values.get(control_id) != value:
                self._version += 1
            self._output_values[control_id] = value

    # --- Consumer side (render timer) ------------------------------------------

    def drain(self) -> list[ControllerEvent]:
        """Pop all queued events, fold them into current state, and return them."""
        drained: list[ControllerEvent] = []
        while True:
            try:
                event = self._events.get_nowait()
            except queue.Empty:
                break
            drained.append(event)
        if drained:
            with self._lock:
                for event in drained:
                    self._apply(event)
        return drained

    def _apply(self, event: ControllerEvent) -> None:
        self._values[event.control_id] = event.value
        if event.pressed is not None:
            self._pressed[event.control_id] = event.pressed
        magnitude = abs(event.value)
        self._last_event_at = event.timestamp
        self._activity.append((event.timestamp, magnitude))
        self._version += 1

    # --- Reads (UI render path) -------------------------------------------------

    def connection(self) -> ConnectionState:
        with self._lock:
            return self._connection

    def value(self, control_id: str) -> float:
        with self._lock:
            return self._values.get(control_id, 0.0)

    def output_value(self, control_id: str) -> int:
        with self._lock:
            return self._output_values.get(control_id, 64 if _is_centered(control_id) else 0)

    def is_pressed(self, control_id: str) -> bool:
        with self._lock:
            return self._pressed.get(control_id, False)

    def stick_vector(self, stick: str) -> tuple[float, float]:
        x_id, y_id = STICKS[stick]
        with self._lock:
            return self._values.get(x_id, 0.0), self._values.get(y_id, 0.0)

    def activity_level(self) -> float:
        """Recent peak input magnitude 0..1 (drives the Live Input pill)."""
        now = monotonic()
        with self._lock:
            recent = [m for t, m in self._activity if now - t < 0.5]
        return max(recent, default=0.0)

    def activity_series(self) -> list[float]:
        """Bucketed recent magnitudes for the Input Activity bar graph."""
        now = monotonic()
        with self._lock:
            return [m for t, m in self._activity if now - t < _ACTIVITY_SECONDS]

    def is_live(self) -> bool:
        with self._lock:
            return monotonic() - self._last_event_at < 1.0 and self._connection.connected

    def version(self) -> int:
        with self._lock:
            return self._version


def _is_centered(control_id: str) -> bool:
    try:
        from app.controller import control_ids

        control = control_ids.get_control(control_id)
        return control.kind == "axis" or control.group == "dpad"
    except Exception:
        return False
