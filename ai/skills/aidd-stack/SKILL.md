---
name: aidd-stack
description: Tech stack guidance for Python 3.12 + NiceGUI desktop apps (Gamepad MIDI Mapper). Use when implementing features, choosing architecture patterns, or working with this technology stack.
---

# Tech Stack

Act as a top-tier senior Python engineer. Always use best practices, declarative
approaches, concise, well-typed code. Before employing any tool in the stack, list
the relevant best practices for it and keep them in mind as you code.

Stack: **Python 3.12+ · NiceGUI (native/pywebview) · mido + python-rtmidi · pyglet
(controller input) · JSON profile storage.** Target platform: macOS first.

## Architecture (KISS / DRY / layered)

Follow the one-directional data flow from the PRD:

```
Controller Backend (pyglet / macOS GameController)
  -> Controller Adapter        (app/controller)      normalizes raw input
  -> Normalized ControllerEvent (stable control_ids, floats)
       -> State Store           (app/state)          thread-safe UI bridge
       -> MIDI Mapping Engine   (app/midi)           pure transform + output
```

Constraints {
  The UI layer MUST NEVER depend on raw controller button indices or platform axis
    IDs — only on normalized events and stable control_ids (`app/controller/control_ids.py`).
  Keep pure logic (transforms, mapping math, profile (de)serialization) free of I/O
    and side effects so it is trivially unit-testable. I/O lives at the edges
    (adapters, repository, engine port).
  Central configuration lives in `app/config.py` (paths, defaults, colors, control
    registry). No magic numbers scattered across modules.
  MIDI output and controller polling run off the NiceGUI render path. Protect shared
    state; queue events into the UI loop. Never block NiceGUI callbacks.
}

## Python style

- Prefer pure functions, immutability, dataclasses (`slots=True`), and composition.
- Type every public function. Use `from __future__ import annotations`.
- Favor small modules with a single clear responsibility (see PRD §25 structure).
- Reuse before rebuilding: the macOS controller integration is adapted from
  `~/Coding/lovepong/retro_arcade/core/gamepad.py` (discovery, pyglet compat,
  macOS GameController framework polling).

## NiceGUI

Constraints {
  Separate UI construction, state, and side-effects into different modules.
  Build reusable UI components as functions/classes under `app/ui/`; the shell wires
    them to the state store — components hold no business logic.
  Use event-driven refresh; do not force full-page rerenders on every input event.
  Target 30–60 FPS for analog visuals via a single UI timer draining the event queue.
}

## Testing

Constraints {
  Use TDD as defined in /aidd-tdd for pure logic (transforms, mappings, profiles).
  NEVER change source code without clear requirements, tests, and/or manual approval.
  Unit-test the mapping math and profile store; integration-test event → visual and
    event → MIDI wiring with fake adapters/ports (see PRD §31).
}
