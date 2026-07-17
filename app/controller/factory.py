"""Backend selection and adapter assembly (PRD §22).

`auto` prefers the macOS GameController backend (reliable under Cocoa) and falls back
to the pyglet backend; `mock` forces the synthetic device. The env var GAMEPAD_BACKEND
overrides the stored setting, so UI work needs no hardware.
"""

from __future__ import annotations

import logging
import os
import sys

from app.controller.adapter import ControllerBackend, PollingControllerAdapter, Snapshot
from app.state.store import ConnectionState


class AutoBackend:
    """Try the macOS GameController backend, then pyglet — whichever has a device."""

    def __init__(self) -> None:
        self._backends: list[ControllerBackend] = []
        if sys.platform == "darwin":
            from app.controller.macos_backend import MacOSGameControllerBackend

            self._backends.append(MacOSGameControllerBackend())
        from app.controller.pyglet_backend import PygletBackend

        self._backends.append(PygletBackend())
        self._active: ControllerBackend | None = None

    def reconnect(self) -> None:
        # Prefer GameController whenever it has a device (it does the controller
        # handshake and is focus-independent). Only fall back to pyglet if GC has
        # nothing. Re-evaluated on each (re)connect so a mode change can switch us.
        for backend in self._backends:  # GameController first, then pyglet
            backend.reconnect()
            if getattr(backend, "available", lambda: False)():
                self._activate(backend)
                return
        self._active = None

    def _activate(self, backend: ControllerBackend) -> None:
        if backend is self._active:
            return
        if self._active is not None:  # switching: release the previous device
            try:
                self._active.close()
            except Exception:
                pass
        self._active = backend
        logging.getLogger(__name__).info(
            "controller backend active: %s", type(backend).__name__
        )

    def poll(self) -> Snapshot | None:
        if self._active is None:
            return None
        return self._active.poll()

    def describe(self) -> ConnectionState:
        if self._active is None:
            return ConnectionState(connected=False)
        return self._active.describe()

    def close(self) -> None:
        for backend in self._backends:
            backend.close()


def resolve_backend_name(setting: str) -> str:
    return os.environ.get("GAMEPAD_BACKEND", setting or "auto").lower()


def create_backend(name: str) -> ControllerBackend:
    if name == "mock":
        from app.controller.mock_backend import MockBackend

        return MockBackend()
    if name == "macos":
        from app.controller.macos_backend import MacOSGameControllerBackend

        return MacOSGameControllerBackend()
    if name == "pyglet":
        from app.controller.pyglet_backend import PygletBackend

        return PygletBackend()
    return AutoBackend()


def create_adapter(
    setting: str, *, on_connection=None
) -> tuple[PollingControllerAdapter, str]:
    """Return (adapter, resolved_backend_name)."""
    name = resolve_backend_name(setting)
    backend = create_backend(name)
    return PollingControllerAdapter(backend, on_connection=on_connection), name
