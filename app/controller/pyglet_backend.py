"""pyglet controller/joystick backend (fallback; adapted from lovepong's gamepad.py).

Reuses lovepong's pyglet compat shims (Switch Pro mappings + the macOS HID cookie
guard) but reads every normalized control instead of collapsing to game actions.

On macOS the :mod:`app.controller.macos_backend` is preferred (it polls cleanly under
Cocoa). This backend covers non-Cocoa/pyglet-native cases and hardware the GameController
framework doesn't standardize. It pumps pyglet's platform event loop each poll so the
Controller attribute values refresh. Needs on-hardware calibration.
"""

from __future__ import annotations

import logging

from app.controller.adapter import Snapshot
from app.state.store import ConnectionState

logger = logging.getLogger(__name__)

# Verbatim from lovepong: teaches pyglet the Switch Pro GUIDs so an 8BitDo/Switch-mode
# pad is exposed as a standardized Controller on macOS.
_SWITCH_PRO_MAPPINGS = """
030000007e0500000920000001000000,Nintendo Switch Pro Controller,a:b0,b:b1,back:b8,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,dpup:h0.1,guide:b12,leftshoulder:b4,leftstick:b10,lefttrigger:b6,leftx:a0,lefty:a1,rightshoulder:b5,rightstick:b11,righttrigger:b7,rightx:a2,righty:a3,start:b9,x:b2,y:b3,platform:Mac OS X,
030000007e0500000920000000000000,Nintendo Switch Pro Controller,a:b0,b:b1,back:b8,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,dpup:h0.1,guide:b12,leftshoulder:b4,leftstick:b10,lefttrigger:b6,leftx:a0,lefty:a1,rightshoulder:b5,rightstick:b11,righttrigger:b7,rightx:a2,righty:a3,start:b9,x:b2,y:b3,platform:Mac OS X,
"""

_compat_installed = False


def _install_compat() -> None:
    """Install lovepong's pyglet fixes: Switch Pro mappings + Darwin HID guard."""
    global _compat_installed
    if _compat_installed:
        return
    _compat_installed = True
    try:
        from pyglet.input.controller import add_mappings_from_string

        add_mappings_from_string(_SWITCH_PRO_MAPPINGS)
    except Exception:
        pass
    try:
        from pyglet.input.macos import darwin_hid

        device_cls = darwin_hid.PygletDevice
        if getattr(device_cls, "_gmm_cookie_guard", False):
            return
        original = device_cls.device_value_changed

        def guarded(self, hid_device, hid_value):
            if hid_value.element.cookie not in self._controls:
                return
            original(self, hid_device, hid_value)

        device_cls.device_value_changed = guarded
        device_cls._gmm_cookie_guard = True
    except Exception:
        pass


def _f(obj: object, attr: str) -> float:
    try:
        return float(getattr(obj, attr, 0.0) or 0.0)
    except Exception:
        return 0.0


def _b(obj: object, attr: str) -> float:
    return 1.0 if bool(getattr(obj, attr, False)) else 0.0


class PygletBackend:
    def __init__(self) -> None:
        self._controller: object | None = None
        self._name: str | None = None
        self._last_seen: str | None = None

    def available(self) -> bool:
        return self._controller is not None

    def reconnect(self) -> None:
        if self._controller is not None:
            return
        _install_compat()
        try:
            import pyglet

            controllers = list(pyglet.input.get_controllers())
            joysticks = list(pyglet.input.get_joysticks())
            devices = list(pyglet.input.get_devices())
        except Exception as exc:
            logger.debug("pyglet enumeration failed: %s", exc)
            controllers = joysticks = devices = []
        seen = (f"controllers={[getattr(c, 'name', '?') for c in controllers]} "
                f"joysticks={[getattr(j, 'name', '?') for j in joysticks]} "
                f"devices={[getattr(d, 'name', '?') for d in devices]}")
        if seen != self._last_seen:  # log only on change (no spam)
            self._last_seen = seen
            logger.info("pyglet enumeration: %s", seen)
        if not controllers:
            return
        controller = controllers[0]
        try:
            controller.open()
        except Exception as exc:
            logger.info("pyglet controller open failed: %s", exc)
            return
        self._name = str(getattr(controller, "name", None) or "Gamepad")
        logger.info("pyglet controller opened: %s", self._name)
        self._controller = controller

    def describe(self) -> ConnectionState:
        if self._controller is None:
            return ConnectionState(connected=False)
        return ConnectionState(connected=True, controller_name=self._name)

    def poll(self) -> Snapshot | None:
        if self._controller is None:
            return None
        self._pump()
        pad = self._controller
        # Sticks: pyglet is y-down positive; negate y so +y = up (lovepong convention).
        return {
            "left_stick_x": _f(pad, "leftx"),
            "left_stick_y": -_f(pad, "lefty"),
            "right_stick_x": _f(pad, "rightx"),
            "right_stick_y": -_f(pad, "righty"),
            "left_trigger": _f(pad, "lefttrigger"),
            "right_trigger": _f(pad, "righttrigger"),
            "button_a": _b(pad, "a"),
            "button_b": _b(pad, "b"),
            "button_x": _b(pad, "x"),
            "button_y": _b(pad, "y"),
            "dpad_up": _b(pad, "dpup"),
            "dpad_down": _b(pad, "dpdown"),
            "dpad_left": _b(pad, "dpleft"),
            "dpad_right": _b(pad, "dpright"),
            "left_shoulder": _b(pad, "leftshoulder"),
            "right_shoulder": _b(pad, "rightshoulder"),
            "left_stick_press": _b(pad, "leftstick"),
            "right_stick_press": _b(pad, "rightstick"),
            "button_minus": _b(pad, "back"),
            "button_plus": _b(pad, "start"),
            "button_home": _b(pad, "guide"),
        }

    def close(self) -> None:
        if self._controller is not None:
            try:
                self._controller.close()
            except Exception:
                pass
        self._controller = None

    @staticmethod
    def _pump() -> None:
        """Best-effort refresh of device values (see notes in module docstring)."""
        try:
            import pyglet

            loop = pyglet.app.platform_event_loop
            loop.dispatch_posted_events()
            loop.step(0.0)
        except Exception:
            pass
