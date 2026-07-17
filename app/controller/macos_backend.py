"""macOS GameController-framework backend (adapted from lovepong's gamepad.py).

Reuses lovepong's approach of polling Apple's GameController framework via pyobjc.
Under a Cocoa app (NiceGUI native/pywebview) the framework updates controller values
on the main run loop, so this backend simply reads the latest cached values from the
poll thread — the most reliable path on macOS.

Unlike lovepong (which collapses input to a few game *actions*), this reads every
normalized control so the twin and MIDI engine see the full device state.

NOTE: button/axis method names are calibrated for extended gamepads; verify against a
physical 8BitDo pad on first hardware run.
"""

from __future__ import annotations

import logging
import sys

from app.controller.adapter import Snapshot
from app.state.store import ConnectionState

logger = logging.getLogger(__name__)


def _load_gc_class() -> object | None:
    if sys.platform != "darwin":
        return None
    try:
        import objc
        from Foundation import NSBundle

        bundle = NSBundle.bundleWithPath_(
            "/System/Library/Frameworks/GameController.framework"
        )
        if bundle is None or not bundle.load():
            return None
        return objc.lookUpClass("GCController")
    except Exception:
        return None


def _controllers(gc_class: object | None) -> list[object]:
    if gc_class is None:
        return []
    try:
        return list(gc_class.controllers())
    except Exception:
        return []


def _call(obj: object | None, method: str) -> object | None:
    if obj is None:
        return None
    fn = getattr(obj, method, None)
    if fn is None:
        return None
    try:
        return fn()
    except Exception:
        return None


def _axis(gamepad: object, pad: str, axis: str) -> float:
    element = _call(_call(gamepad, pad), axis)
    value = _call(element, "value")
    try:
        return float(value) if value is not None else 0.0
    except Exception:
        return 0.0


def _button(gamepad: object, method: str) -> float:
    element = _call(gamepad, method)
    value = _call(element, "value")
    try:
        return float(value) if value is not None else 0.0
    except Exception:
        return 0.0


class MacOSGameControllerBackend:
    """Poll the first connected macOS-recognized controller for all controls."""

    def __init__(self) -> None:
        self._gc_class = _load_gc_class()
        self._configured = False
        self._last_names: list[str] | None = None

    def available(self) -> bool:
        return bool(_controllers(self._gc_class))

    def reconnect(self) -> None:
        if self._gc_class is None:
            self._gc_class = _load_gc_class()
        if self._gc_class is None:
            logger.debug("GameController framework not available")
            return
        controllers = _controllers(self._gc_class)
        names = [str(_call(c, "vendorName")) for c in controllers]
        if names != self._last_names:  # only log when the set changes (no spam)
            self._last_names = names
            logger.info("GameController: %d controller(s): %s", len(controllers), names)
            for c in controllers:
                logger.info(
                    "  profiles: extendedGamepad=%s micro=%s",
                    _call(c, "extendedGamepad") is not None,
                    _call(c, "microGamepad") is not None,
                )

    def describe(self) -> ConnectionState:
        controllers = _controllers(self._gc_class)
        if not controllers:
            return ConnectionState(connected=False)
        name = _call(controllers[0], "vendorName") or "macOS Game Controller"
        battery = self._battery(controllers[0])
        return ConnectionState(connected=True, controller_name=str(name), battery_level=battery)

    def poll(self) -> Snapshot | None:
        controllers = _controllers(self._gc_class)
        if not controllers:
            return None
        gamepad = _call(controllers[0], "extendedGamepad")
        if gamepad is None:
            return None

        # Apple thumbstick/dpad axes are already y-up positive; keep +y = up.
        snap: Snapshot = {
            "left_stick_x": _axis(gamepad, "leftThumbstick", "xAxis"),
            "left_stick_y": _axis(gamepad, "leftThumbstick", "yAxis"),
            "right_stick_x": _axis(gamepad, "rightThumbstick", "xAxis"),
            "right_stick_y": _axis(gamepad, "rightThumbstick", "yAxis"),
            "left_trigger": _button(gamepad, "leftTrigger"),
            "right_trigger": _button(gamepad, "rightTrigger"),
            "button_a": _button(gamepad, "buttonA"),
            "button_b": _button(gamepad, "buttonB"),
            "button_x": _button(gamepad, "buttonX"),
            "button_y": _button(gamepad, "buttonY"),
            "left_shoulder": _button(gamepad, "leftShoulder"),
            "right_shoulder": _button(gamepad, "rightShoulder"),
            "left_stick_press": _button(gamepad, "leftThumbstickButton"),
            "right_stick_press": _button(gamepad, "rightThumbstickButton"),
            "button_plus": _button(gamepad, "buttonMenu"),      # Plus / Start
            "button_minus": _button(gamepad, "buttonOptions"),  # Minus / Select
            "button_home": _button(gamepad, "buttonHome"),
        }
        # D-pad exposes both discrete buttons and an axis pair; prefer buttons.
        dpad = _call(gamepad, "dpad")
        snap["dpad_up"] = _button(dpad, "up") if dpad else 0.0
        snap["dpad_down"] = _button(dpad, "down") if dpad else 0.0
        snap["dpad_left"] = _button(dpad, "left") if dpad else 0.0
        snap["dpad_right"] = _button(dpad, "right") if dpad else 0.0
        return snap

    def close(self) -> None:
        pass

    @staticmethod
    def _battery(controller: object) -> float | None:
        battery = _call(controller, "battery")
        level = _call(battery, "batteryLevel")
        try:
            return float(level) if level is not None else None
        except Exception:
            return None
