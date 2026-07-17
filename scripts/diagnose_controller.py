"""Controller diagnostic: which backend actually reads your gamepad?

Run it, then move the sticks and press buttons when prompted:

    .venv/bin/python scripts/diagnose_controller.py

It tests the macOS GameController framework and pyglet independently and reports
which one sees live input. Paste the output back so the adapter can be pointed at
the working path.
"""

from __future__ import annotations

import sys
import time


def diag_macos() -> None:
    print("\n=== macOS GameController framework ===")
    if sys.platform != "darwin":
        print("not macOS — skipping")
        return
    try:
        import objc
        from Foundation import NSBundle, NSDate, NSRunLoop

        bundle = NSBundle.bundleWithPath_("/System/Library/Frameworks/GameController.framework")
        if bundle is None or not bundle.load():
            print("could not load GameController.framework")
            return
        GCController = objc.lookUpClass("GCController")
    except Exception as exc:
        print(f"pyobjc/GameController unavailable: {exc}")
        return

    run_loop = NSRunLoop.currentRunLoop()

    def pump(seconds: float) -> None:
        run_loop.runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(seconds))

    try:
        GCController.startWirelessControllerDiscoveryWithCompletionHandler_(None)
    except Exception:
        pass
    print("scanning 2s for controllers...")
    pump(2.0)
    controllers = list(GCController.controllers())
    if not controllers:
        print("RESULT: no GameController-recognized controllers found")
        return
    names = [str(c.vendorName()) for c in controllers]
    print(f"found: {names}")
    gp = controllers[0].extendedGamepad()
    if gp is None:
        print("RESULT: controller present but exposes no extendedGamepad profile")
        return

    print(">>> move sticks / press buttons now (6s)...")
    seen: set[tuple] = set()
    end = time.time() + 6
    while time.time() < end:
        pump(0.05)
        vals = (
            round(float(gp.leftThumbstick().xAxis().value()), 2),
            round(float(gp.leftThumbstick().yAxis().value()), 2),
            round(float(gp.buttonA().value()), 2),
            round(float(gp.rightTrigger().value()), 2),
        )
        if vals != (0, 0, 0, 0) and vals not in seen:
            seen.add(vals)
            print("  live (lx, ly, A, RT):", vals)
    print("RESULT: GameController SAW MOVEMENT ✅" if seen else "RESULT: GameController saw NOTHING ❌")


def diag_pyglet() -> None:
    print("\n=== pyglet ===")
    try:
        import pyglet

        from app.controller.pyglet_backend import _install_compat

        _install_compat()
        controllers = list(pyglet.input.get_controllers())
    except Exception as exc:
        print(f"pyglet unavailable: {exc}")
        return
    print(f"controllers: {[getattr(c, 'name', '?') for c in controllers] or 'NONE'}")
    if not controllers:
        joys = list(pyglet.input.get_joysticks())
        print(f"joysticks: {[getattr(j, 'name', '?') for j in joys] or 'NONE'}")
        if not joys:
            print("RESULT: pyglet found no device")
            return
    controller = controllers[0]
    try:
        controller.open()
    except Exception as exc:
        print(f"open failed: {exc}")
        return

    print(">>> move sticks / press buttons now (6s)...")
    seen: set[tuple] = set()
    end = time.time() + 6
    while time.time() < end:
        try:
            pyglet.clock.tick()
            pyglet.app.platform_event_loop.step(0.02)
        except Exception:
            time.sleep(0.02)
        vals = (
            round(float(getattr(controller, "leftx", 0.0)), 2),
            round(float(getattr(controller, "lefty", 0.0)), 2),
            bool(getattr(controller, "a", False)),
            round(float(getattr(controller, "righttrigger", 0.0)), 2),
        )
        if vals != (0, 0, False, 0) and vals not in seen:
            seen.add(vals)
            print("  live (lx, ly, A, RT):", vals)
    print("RESULT: pyglet SAW MOVEMENT ✅" if seen else "RESULT: pyglet saw NOTHING ❌")


if __name__ == "__main__":
    print("Gamepad diagnostic — have your controller connected and awake.")
    diag_macos()
    diag_pyglet()
    print("\nDone. Paste this whole output back.")
