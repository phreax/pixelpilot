# Vision — PixelPilot

## What it is
A small, native macOS desktop app that connects a generic 8BitDo-style gamepad,
shows a live digital twin of the controller, and maps every input to MIDI messages
for use with TouchDesigner, Resolume, MadMapper, Ableton Live, Synesthesia, and similar tools.

Full product spec: [`specs/gamepad-midi-mapper-prd.md`](specs/gamepad-midi-mapper-prd.md).

## Goals
- Detect and display the connected gamepad; auto-reconnect on drop.
- Live input feedback on a controller digital twin (magenta overlays, direction triangles).
- Convert buttons and axes to MIDI (CC + Note), shipping a complete default CC map.
- Visual MIDI Map Mode: select any control and edit its mapping.
- Reusable JSON profiles that persist between launches.
- Clean, modern, flat, "creative tool" look — the controller is the hero element.

## Non-negotiables
- **Platform:** macOS first.
- **Stack:** Python 3.12+, NiceGUI, `mido` + `python-rtmidi`, JSON profiles.
- **Layering:** UI never touches raw controller indices/axis IDs — only normalized
  events and stable `control_id`s behind the Controller Adapter.
- **Reuse:** macOS controller integration is adapted from `~/Coding/lovepong`
  (`retro_arcade/core/gamepad.py`).
- **Architecture:** KISS, DRY, one-directional data flow, central settings in
  `app/config.py`, pure testable logic separated from I/O at the edges.
- **Performance:** input→visual < 50 ms, input→MIDI < 20 ms; UI responsive at 250 Hz polling.

## UX principles
- Purple = configuration/selection. Magenta = live input. Green = positive status.
- Do not recolor the controller between light/dark themes.
- Non-blocking error/empty states; never crash on controller or MIDI disconnect.
- Lower-left panel is exactly **Input Activity**. No **MIDI Thru** in the MVP.

## Success criteria
The 19 MVP acceptance criteria in PRD §32.
