"""Interactive live controller monitor (macOS GameController framework).

Streams every control change so we can see, in real time, whether the GameController
framework receives your pad's input — and whether it works WITHOUT the app being
focused (via shouldMonitorBackgroundEvents).

    .venv/bin/python -u scripts/controller_live.py [seconds]

Press buttons and move sticks while it runs. Each change prints a line.
"""

from __future__ import annotations

import sys
import time


def main(duration: float) -> None:
    try:
        import objc
        from Foundation import NSBundle, NSDate, NSRunLoop
    except Exception as exc:
        print(f"pyobjc unavailable: {exc}")
        return

    bundle = NSBundle.bundleWithPath_("/System/Library/Frameworks/GameController.framework")
    if bundle is None or not bundle.load():
        print("could not load GameController.framework")
        return
    GCController = objc.lookUpClass("GCController")

    # Receive input even when this process is NOT the frontmost app (the focus fix).
    try:
        GCController.setShouldMonitorBackgroundEvents_(True)
        print("shouldMonitorBackgroundEvents = True")
    except Exception as exc:
        print(f"could not set background events: {exc}")

    try:
        GCController.startWirelessControllerDiscoveryWithCompletionHandler_(None)
    except Exception:
        pass

    run_loop = NSRunLoop.currentRunLoop()

    def pump(seconds: float) -> None:
        run_loop.runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(seconds))

    print("scanning 2s for controllers...")
    pump(2.0)
    controllers = list(GCController.controllers())
    if not controllers:
        print("RESULT: GameController sees NO controllers ❌  (pad may be in a mode macOS doesn't expose)")
        return

    c = controllers[0]
    print(f"controller: vendor={c.vendorName()}  category={_call(c, 'productCategory')}")
    gp = c.extendedGamepad()
    if gp is None:
        print("RESULT: no extendedGamepad profile; profiles present:",
              _call(c, "physicalInputProfile"))
        return

    reads = {
        "LX": lambda: gp.leftThumbstick().xAxis().value(),
        "LY": lambda: gp.leftThumbstick().yAxis().value(),
        "RX": lambda: gp.rightThumbstick().xAxis().value(),
        "RY": lambda: gp.rightThumbstick().yAxis().value(),
        "A": lambda: gp.buttonA().value(),
        "B": lambda: gp.buttonB().value(),
        "X": lambda: gp.buttonX().value(),
        "Y": lambda: gp.buttonY().value(),
        "LT": lambda: gp.leftTrigger().value(),
        "RT": lambda: gp.rightTrigger().value(),
    }
    last: dict[str, float] = {k: 0.0 for k in reads}
    changes = 0
    print(f">>> PRESS BUTTONS / MOVE STICKS NOW for {duration:.0f}s "
          "(try with the window NOT focused too)...\n")
    end = time.time() + duration
    while time.time() < end:
        pump(0.03)
        for name, fn in reads.items():
            try:
                val = round(float(fn()), 2)
            except Exception:
                continue
            if abs(val - last[name]) > 0.08:
                last[name] = val
                changes += 1
                print(f"  {time.strftime('%H:%M:%S')}  {name} = {val}")
    print(f"\nRESULT: {'GameController RECEIVED INPUT ✅' if changes else 'GameController got NOTHING ❌'} "
          f"({changes} changes)")


def _call(obj, method):
    fn = getattr(obj, method, None)
    try:
        return fn() if fn else None
    except Exception:
        return None


if __name__ == "__main__":
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 40.0
    main(secs)
