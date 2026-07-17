"""Controller adapter interface and the shared polling driver (PRD §22).

A *backend* knows how to read a full snapshot of normalized control values from some
device source. The :class:`PollingControllerAdapter` owns the threading, diffing, and
event emission that every backend shares — backends stay tiny and focused on reading.

Downstream code depends only on :class:`ControllerAdapter` and normalized events.
"""

from __future__ import annotations

import logging
import threading
from time import monotonic
from collections.abc import Callable
from typing import Protocol

from app.config import POLL_RATE_HZ
from app.controller import control_ids
from app.controller.events import ControllerEvent
from app.state.store import ConnectionState

logger = logging.getLogger(__name__)

EventHandler = Callable[[ControllerEvent], None]

# A full snapshot: control_id -> normalized value. Buttons 0.0/1.0, axes -1..1,
# triggers 0..1. Missing controls default to 0.0.
Snapshot = dict[str, float]

_ANALOG_EPSILON = 0.004  # ignore sub-perceptual analog jitter between polls
_BUTTON_THRESHOLD = 0.5


class ControllerBackend(Protocol):
    """A device source that can be polled for a normalized snapshot."""

    def poll(self) -> Snapshot | None:
        """Return current values, or None when no controller is connected."""
        ...

    def describe(self) -> ConnectionState:
        """Return current connection state (name/battery)."""
        ...

    def reconnect(self) -> None:
        """(Re)discover and open a device. Safe to call repeatedly."""
        ...

    def close(self) -> None:
        ...


class ControllerAdapter(Protocol):
    """Public adapter contract consumed by the app (PRD §22)."""

    def start(self, on_event: EventHandler) -> None: ...
    def stop(self) -> None: ...
    def get_connected_controller(self) -> ConnectionState: ...
    def reconnect(self) -> None: ...


class PollingControllerAdapter:
    """Drives a :class:`ControllerBackend` on a background thread and emits edges.

    Reused by every backend, so button/axis diffing and reconnection live in exactly
    one place (DRY). Emits a normalized :class:`ControllerEvent` only when a value
    meaningfully changes.
    """

    def __init__(
        self,
        backend: ControllerBackend,
        *,
        poll_rate_hz: int = POLL_RATE_HZ,
        on_connection: Callable[[ConnectionState], None] | None = None,
    ) -> None:
        self._backend = backend
        self._interval = 1.0 / max(1, poll_rate_hz)
        self._on_connection = on_connection
        self._on_event: EventHandler | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._last: Snapshot = {}
        self._connected = False

    # --- ControllerAdapter interface -------------------------------------------

    def start(self, on_event: EventHandler) -> None:
        if self._thread is not None:
            return
        self._on_event = on_event
        self._stop.clear()
        # NB: do NOT open the device here. Backends that rely on a run loop (pyglet
        # HID) must open AND poll on the same thread, so the first reconnect happens
        # inside _run on the poll thread.
        self._thread = threading.Thread(target=self._run, name="controller-poll", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        self._backend.close()

    def get_connected_controller(self) -> ConnectionState:
        return self._backend.describe()

    def reconnect(self) -> None:
        self._backend.reconnect()

    # --- Internals --------------------------------------------------------------

    def _run(self) -> None:
        self._backend.reconnect()  # open on the poll thread (run-loop affinity)
        last_reconnect = monotonic()
        while not self._stop.wait(self._interval):
            try:
                snapshot = self._backend.poll()
            except Exception as exc:  # never let a backend hiccup kill the thread
                logger.debug("controller poll error: %s", exc)
                snapshot = None
            self._update_connection(snapshot is not None)
            if snapshot is None:
                if self._last:
                    self._last = {}
                now = monotonic()
                if now - last_reconnect >= 1.0:  # throttle background reconnect (PRD §9)
                    last_reconnect = now
                    self._backend.reconnect()
                continue
            self._emit_diff(snapshot)

    def _update_connection(self, connected: bool) -> None:
        if connected != self._connected:
            self._connected = connected
            if self._on_connection is not None:
                self._on_connection(self._backend.describe())

    def _emit_diff(self, snapshot: Snapshot) -> None:
        handler = self._on_event
        if handler is None:
            return
        for cid in control_ids.CONTROL_IDS:
            kind = control_ids.CONTROLS_BY_ID[cid].kind
            new = snapshot.get(cid, 0.0)
            old = self._last.get(cid, 0.0)
            if kind == "button":
                if (new >= _BUTTON_THRESHOLD) != (old >= _BUTTON_THRESHOLD):
                    pressed = new >= _BUTTON_THRESHOLD
                    handler(ControllerEvent(cid, "button", 1.0 if pressed else 0.0, pressed))
            else:
                if abs(new - old) >= _ANALOG_EPSILON:
                    event_type = "trigger" if kind == "trigger" else "axis"
                    handler(ControllerEvent(cid, event_type, new))
        self._last = snapshot
