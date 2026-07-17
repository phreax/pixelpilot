"""Interactive live controller monitor (pyglet / generic HID).

Streams every control change so we can see whether pyglet receives your pad's input
when we pump its event loop, and whether focus matters.

    .venv/bin/python -u scripts/controller_live_pyglet.py [seconds]

Press buttons / move sticks while it runs; try defocusing the terminal partway.
"""

from __future__ import annotations

import sys
import time


def main(duration: float) -> None:
    import pyglet

    from app.controller.pyglet_backend import _install_compat

    _install_compat()

    controllers = list(pyglet.input.get_controllers())
    joysticks = list(pyglet.input.get_joysticks())
    print(f"pyglet controllers: {[getattr(c, 'name', '?') for c in controllers] or 'NONE'}")
    print(f"pyglet joysticks:   {[getattr(j, 'name', '?') for j in joysticks] or 'NONE'}")

    device = controllers[0] if controllers else (joysticks[0] if joysticks else None)
    if device is None:
        print("RESULT: pyglet found NO device ❌")
        return
    kind = "controller" if controllers else "joystick"
    print(f"using {kind}: {getattr(device, 'name', '?')}")
    try:
        device.open()
    except Exception as exc:
        print(f"open failed: {exc}")
        return

    if kind == "controller":
        reads = {
            "LX": lambda: device.leftx, "LY": lambda: device.lefty,
            "RX": lambda: device.rightx, "RY": lambda: device.righty,
            "LT": lambda: device.lefttrigger, "RT": lambda: device.righttrigger,
            "A": lambda: 1.0 if device.a else 0.0, "B": lambda: 1.0 if device.b else 0.0,
            "X": lambda: 1.0 if device.x else 0.0, "Y": lambda: 1.0 if device.y else 0.0,
            "start": lambda: 1.0 if device.start else 0.0,
            "back": lambda: 1.0 if device.back else 0.0,
        }
    else:
        reads = {
            "X": lambda: device.x, "Y": lambda: device.y,
            "RX": lambda: getattr(device, "rx", 0.0), "RY": lambda: getattr(device, "ry", 0.0),
            "Z": lambda: getattr(device, "z", 0.0), "RZ": lambda: getattr(device, "rz", 0.0),
            "hatx": lambda: device.hat_x, "haty": lambda: device.hat_y,
            "btns": lambda: sum(1 for b in getattr(device, "buttons", []) if b),
        }

    last = {k: 0.0 for k in reads}
    changes = 0
    print(f"\n>>> PRESS BUTTONS / MOVE STICKS NOW for {duration:.0f}s "
          "(try defocusing the terminal partway)...\n")
    end = time.time() + duration
    while time.time() < end:
        try:
            pyglet.clock.tick()
            pyglet.app.platform_event_loop.step(0.02)
        except Exception:
            time.sleep(0.02)
        for name, fn in reads.items():
            try:
                val = round(float(fn()), 2)
            except Exception:
                continue
            if abs(val - last[name]) > 0.08:
                last[name] = val
                changes += 1
                print(f"  {time.strftime('%H:%M:%S')}  {name} = {val}")
    print(f"\nRESULT: {'pyglet RECEIVED INPUT ✅' if changes else 'pyglet got NOTHING ❌'} "
          f"({changes} changes)")


if __name__ == "__main__":
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 40.0
    main(secs)
