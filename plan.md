# Plan

Priorities and active epics for the Gamepad MIDI Mapper. Source of truth for scope:
[`vision.md`](vision.md) and [`specs/gamepad-midi-mapper-prd.md`](specs/gamepad-midi-mapper-prd.md).

## Active epic

- **Gamepad MIDI Mapper MVP** — [`tasks/gamepad-midi-mapper-mvp.md`](tasks/gamepad-midi-mapper-mvp.md)
  Ship the PRD §32 MVP: macOS NiceGUI app mapping a gamepad to MIDI with a live digital
  twin, editable auto-saving JSON profiles, reusing the lovepong controller integration.
  15 dependency-ordered tasks reconciling the existing `app/` spike and adding tests.

## Discovery artifacts

- Personas, journey, and story map: [`plan/story-map/`](plan/story-map/)

## Next steps

1. Execute the epic top-to-bottom in auto mode (self-`/review`, `/commit` every 3 tasks).
2. Verify the app launches and the twin renders (`GAMEPAD_BACKEND=mock python -m app.main`).
3. On-hardware calibration of the macOS backend + twin overlay coordinates.
