"""macOS GameController-framework backend (adapted from lovepong's gamepad.py).

Reuses lovepong's approach of polling Apple's GameController framework via pyobjc.
NiceGUI native and pywebview split the server and Cocoa window across processes, so
the app cannot reliably read GCController from its own worker/timer callbacks. This
backend runs a tiny helper process whose main thread owns an NSRunLoop, polls
GameController there, and streams normalized snapshots back to the app process.

Unlike lovepong (which collapses input to a few game *actions*), this reads every
normalized control so the twin and MIDI engine see the full device state.

NOTE: button/axis method names are calibrated for extended gamepads; verify against a
physical 8BitDo pad on first hardware run.
"""

from __future__ import annotations

import logging
import json
import os
import select
import subprocess
import sys

from app.controller.adapter import Snapshot
from app.state.store import ConnectionState

logger = logging.getLogger(__name__)
_NSDate: object | None = None
_NSRunLoop: object | None = None
_WORKER_ACTIVE_PUMP_SECONDS = 0.004
_WORKER_IDLE_CONNECTED_PUMP_SECONDS = 0.012
_WORKER_IDLE_DISCONNECTED_PUMP_SECONDS = 0.05


def _load_gc_class() -> object | None:
    if sys.platform != "darwin":
        return None
    try:
        import objc
        from Foundation import NSBundle, NSDate, NSRunLoop

        global _NSDate, _NSRunLoop
        _NSDate = NSDate
        _NSRunLoop = NSRunLoop

        bundle = NSBundle.bundleWithPath_(
            "/System/Library/Frameworks/GameController.framework"
        )
        if bundle is None or not bundle.load():
            return None
        gc_class = objc.lookUpClass("GCController")
        try:
            gc_class.setShouldMonitorBackgroundEvents_(True)
        except Exception:
            pass
        try:
            gc_class.startWirelessControllerDiscoveryWithCompletionHandler_(None)
        except Exception:
            pass
        return gc_class
    except Exception:
        return None


def _pump_run_loop(seconds: float = 0.001) -> None:
    if _NSDate is None or _NSRunLoop is None:
        return
    try:
        run_loop = _NSRunLoop.currentRunLoop()
        deadline = _NSDate.dateWithTimeIntervalSinceNow_(seconds)
        run_loop.runUntilDate_(deadline)
    except Exception:
        pass


def _controllers(gc_class: object | None) -> list[object]:
    if gc_class is None:
        return []
    _pump_run_loop()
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
    """Poll the first macOS-recognized controller via a GameController helper."""

    def __init__(self) -> None:
        self._process: subprocess.Popen[bytes] | None = None
        self._stdout_buffer = b""
        self._connection = ConnectionState(connected=False)
        self._snapshot: Snapshot | None = None

    def available(self) -> bool:
        return sys.platform == "darwin" and self._process is not None and self._process.poll() is None

    def reconnect(self) -> None:
        if sys.platform != "darwin":
            return
        if self._process is not None and self._process.poll() is None:
            self._drain_messages()
            return
        self.close()
        env = {**os.environ, "PYTHONUNBUFFERED": "1"}
        self._process = subprocess.Popen(
            [sys.executable, "-u", "-m", "app.controller.macos_backend", "--worker"],
            cwd=str(os.getcwd()),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        )
        logger.info("GameController helper started pid=%s", self._process.pid)

    def describe(self) -> ConnectionState:
        self._drain_messages()
        return self._connection

    def poll(self) -> Snapshot | None:
        self._drain_messages()
        return self._snapshot if self._connection.connected else None

    def close(self) -> None:
        if self._process is not None:
            if self._process.poll() is None:
                self._process.terminate()
                try:
                    self._process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                    self._process.wait(timeout=0.5)
        self._process = None
        self._stdout_buffer = b""
        self._connection = ConnectionState(connected=False)
        self._snapshot = None

    def _drain_messages(self) -> None:
        if self._process is None or self._process.stdout is None:
            return
        stdout = self._process.stdout
        fd = stdout.fileno()
        pending_snapshot: bytes | None = None
        while True:
            ready, _, _ = select.select([fd], [], [], 0)
            if not ready:
                if pending_snapshot is not None:
                    self._handle_message_line(pending_snapshot)
                return
            try:
                chunk = os.read(fd, 65536)
            except BlockingIOError:
                if pending_snapshot is not None:
                    self._handle_message_line(pending_snapshot)
                return
            if not chunk:
                if pending_snapshot is not None:
                    self._handle_message_line(pending_snapshot)
                return
            self._stdout_buffer += chunk
            while b"\n" in self._stdout_buffer:
                line, self._stdout_buffer = self._stdout_buffer.split(b"\n", 1)
                if _is_snapshot_line(line):
                    pending_snapshot = line
                    continue
                if pending_snapshot is not None:
                    self._handle_message_line(pending_snapshot)
                    pending_snapshot = None
                self._handle_message_line(line)

    def _handle_message_line(self, line: bytes) -> None:
        if not line:
            return
        try:
            message = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        kind = message.get("kind")
        payload = message.get("payload")
        if kind == "connection":
            data = payload if isinstance(payload, dict) else {}
            self._connection = ConnectionState(
                connected=bool(data.get("connected")),
                controller_name=data.get("controller_name"),
                battery_level=data.get("battery_level"),
            )
            if not self._connection.connected:
                self._snapshot = None
        elif kind == "snapshot":
            try:
                self._snapshot = dict(payload)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                pass

    @staticmethod
    def _battery(controller: object) -> float | None:
        battery = _call(controller, "battery")
        level = _call(battery, "batteryLevel")
        try:
            return float(level) if level is not None else None
        except Exception:
            return None


def _game_controller_worker() -> None:
    gc_class = _load_gc_class()
    if gc_class is None:
        _emit_message("connection", {"connected": False})
        return

    last_connection: dict[str, object] | None = None
    last_snapshot: Snapshot | None = None
    while True:
        controllers = _controllers(gc_class)
        connection = _connection_payload(controllers)
        changed = False
        if connection != last_connection:
            last_connection = connection
            _emit_message("connection", connection)
            changed = True

        snapshot = _snapshot_for(controllers)
        if snapshot is not None and snapshot != last_snapshot:
            last_snapshot = snapshot
            _emit_message("snapshot", snapshot)
            changed = True
        elif snapshot is None:
            last_snapshot = None
        _pump_run_loop(
            _worker_pump_seconds(
                connected=bool(connection.get("connected")),
                changed=changed,
            )
        )


def _worker_pump_seconds(*, connected: bool, changed: bool) -> float:
    if changed:
        return _WORKER_ACTIVE_PUMP_SECONDS
    if connected:
        return _WORKER_IDLE_CONNECTED_PUMP_SECONDS
    return _WORKER_IDLE_DISCONNECTED_PUMP_SECONDS


def _is_snapshot_line(line: bytes) -> bool:
    return b'"kind":"snapshot"' in line or b'"kind": "snapshot"' in line


def _connection_payload(controllers: list[object]) -> dict[str, object]:
    if not controllers:
        return {"connected": False}
    controller = controllers[0]
    return {
        "connected": True,
        "controller_name": str(_call(controller, "vendorName") or "macOS Game Controller"),
        "battery_level": MacOSGameControllerBackend._battery(controller),
    }


def _snapshot_for(controllers: list[object]) -> Snapshot | None:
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


def _emit_message(kind: str, payload: object) -> None:
    try:
        print(json.dumps({"kind": kind, "payload": payload}, separators=(",", ":")), flush=True)
    except BrokenPipeError:
        raise SystemExit(0)


def _main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        _game_controller_worker()


if __name__ == "__main__":
    _main()
