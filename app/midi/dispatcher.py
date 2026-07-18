"""Non-blocking MIDI dispatch for controller input bursts.

Controller polling must stay lightweight; MIDI backends can block briefly when the
receiver is busy. This dispatcher moves sends to a worker thread while preserving
ordered input samples, which is important for continuous joystick MIDI output.
"""

from __future__ import annotations

import queue
import threading

from app.config import AXIS_MAX_MSGS_PER_SEC
from app.controller.events import ControllerEvent
from app.midi.engine import MidiEngine

_STOP = object()


class MidiDispatcher:
    def __init__(self, engine: MidiEngine, *, maxsize: int = 512) -> None:
        self._engine = engine
        self._events: queue.Queue[ControllerEvent | object] = queue.Queue(maxsize=maxsize)
        self._thread = threading.Thread(target=self._run, name="PixelPilot MIDI", daemon=True)
        self._running = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread.start()

    def handle_event(self, event: ControllerEvent) -> None:
        """Queue input without blocking the controller polling timer."""
        try:
            self._events.put_nowait(event)
        except queue.Full:
            try:
                self._events.get_nowait()
                self._events.put_nowait(event)
            except queue.Empty:
                pass

    def close(self) -> None:
        if not self._running:
            return
        self._running = False
        try:
            self._events.put_nowait(_STOP)
        except queue.Full:
            try:
                self._events.get_nowait()
                self._events.put_nowait(_STOP)
            except queue.Empty:
                pass
        self._thread.join(timeout=0.5)

    def _run(self) -> None:
        timeout = 1.0 / AXIS_MAX_MSGS_PER_SEC
        while True:
            try:
                item = self._events.get(timeout=timeout)
            except queue.Empty:
                self._engine.tick()
                continue
            if item is _STOP:
                return
            assert isinstance(item, ControllerEvent)
            self._engine.handle_event(item)
            self._engine.tick()
