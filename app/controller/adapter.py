"""Controller adapter interface and the shared polling driver (PRD §22).

A *backend* knows how to read a full snapshot of normalized control values from some
device source. The :class:`PollingControllerAdapter` owns the polling cadence state,
diffing, and event emission that every backend shares — backends stay tiny and focused
on reading.

Downstream code depends only on :class:`ControllerAdapter` and normalized events.
"""

from __future__ import annotations

import logging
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
    def tick(self) -> None: ...
    def get_connected_controller(self) -> ConnectionState: ...
    def reconnect(self) -> None: ...


class PollingControllerAdapter:
    """Drives a :class:`ControllerBackend` from the UI/main loop and emits edges.

    Apple's GameController framework only reliably discovers and updates controller
    values when it is read from a thread with an active run loop. The UI shell calls
    :meth:`tick` from a NiceGUI timer instead of polling from a worker thread; the
    macOS backend delegates the actual GCController reads to its helper process.
    Reused by every backend, so button/axis diffing and reconnection live in exactly
    one place (DRY).
    """

    def __init__(
        self,
        backend: ControllerBackend,
        *,
        poll_rate_hz: int = POLL_RATE_HZ,
        on_connection: Callable[[ConnectionState], None] | None = None,
    ) -> None:
        self._backend = backend
        self._on_connection = on_connection
        self._on_event: EventHandler | None = None
        self._last: Snapshot = {}
        self._connected = False
        self._running = False
        self._last_reconnect = 0.0

    # --- ControllerAdapter interface -------------------------------------------

    def start(self, on_event: EventHandler) -> None:
        self._on_event = on_event
        self._running = True
        # Do not reconnect here: start is called from app startup, while GameController
        # reads must happen from the UI/main loop. The first tick performs discovery.

    def stop(self) -> None:
        self._running = False
        self._on_event = None
        self._last = {}
        self._connected = False
        self._backend.close()

    def tick(self) -> None:
        """Poll once; call from the UI/main-loop timer."""
        if not self._running:
            return
        now = monotonic()
        if self._last_reconnect <= 0.0:
            self._last_reconnect = now
            self._backend.reconnect()
        try:
            snapshot = self._backend.poll()
        except Exception as exc:  # never let a backend hiccup kill the UI timer
            logger.debug("controller poll error: %s", exc)
            snapshot = None
        state = self._backend.describe()
        connected = snapshot is not None or state.connected
        if snapshot is not None and not state.connected:
            state = ConnectionState(connected=True)
        self._update_connection(state, connected)
        if snapshot is None:
            if self._last:
                self._last = {}
            if not connected and now - self._last_reconnect >= 1.0:  # throttle reconnect (PRD §9)
                self._last_reconnect = now
                self._backend.reconnect()
            return
        self._emit_diff(snapshot)

    def get_connected_controller(self) -> ConnectionState:
        return self._backend.describe()

    def reconnect(self) -> None:
        self._last_reconnect = monotonic()
        self._backend.reconnect()

    # --- Internals --------------------------------------------------------------

    def _update_connection(self, state: ConnectionState, connected: bool) -> None:
        if connected != self._connected:
            self._connected = connected
            if self._on_connection is not None:
                self._on_connection(state)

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
