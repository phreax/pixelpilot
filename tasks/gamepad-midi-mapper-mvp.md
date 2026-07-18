# PixelPilot MVP Epic

**Status**: 📋 PLANNED
**Goal**: Ship the PRD §32 MVP — a macOS NiceGUI app that maps a gamepad to MIDI with a live digital twin.

## Overview

Because performers need a cheap gamepad to act as a trustworthy MIDI controller, we
build a layered Python/NiceGUI app where a normalized controller adapter (reusing the
lovepong macOS integration) feeds both a live digital twin and a MIDI mapping engine,
with editable, auto-saving JSON profiles. An un-approved spike already exists under
`app/`; each task below reconciles that spike against its requirements and adds tests,
keeping pure logic separated from I/O per the vision. Tasks are ordered by dependency.

---

## Project scaffold and central config

Establish packaging, the single source of static config, and device-level settings.

**Requirements**:
- Given the repo, should install via `requirements.txt`/`pyproject.toml` on Python 3.12+.
- Given any module needs a path, color, or default, should read it from `app/config.py` only.
- Given a missing or corrupt settings file, should fall back to defaults and rewrite it.

---

## Control registry and normalized events

Define the 23 stable control IDs and the normalized event shape all layers share.

**Requirements**:
- Given a raw device value, should be expressible as a stable `control_id` never a platform index.
- Given the registry, should expose each control's kind (button/axis/trigger) and default CC.

---

## Mapping model and default MIDI map

Model a mapping and the complete factory CC map, with total (de)serialization.

**Requirements**:
- Given the Default profile, should map every control to its PRD §17 CC on channel 1.
- Given a profile dict with unknown or missing fields, should load without error using defaults.
- Given an analog control, should default to continuous mode; a digital control to momentary 127/0.
- Given an axis mapping is loaded or edited, should normalize it to continuous CC output.
- Given a trigger mapping is loaded or edited, should allow continuous, momentary, or toggle behavior.

---

## Profile persistence

Load/save profiles as atomic JSON with graceful recovery and backfill.

**Requirements**:
- Given a mapping change, should write the profile atomically (temp file + replace).
- Given a malformed profile file, should fall back to defaults and preserve the bad file.
- Given a loaded profile missing controls, should backfill them with factory defaults.

---

## MIDI transform math

Pure controller-value → MIDI-value pipeline, fully unit-tested.

**Requirements**:
- Given a centered axis (0.0), should map to the middle of the output range.
- Given a value inside the dead zone, should output the range minimum for that axis.
- Given invert on, should mirror the output; given soft/exponential curve, should shape magnitude preserving sign.
- Given min/max output bounds, should clamp the integer result to 0..127.

---

## MIDI ports and engine

Discover/open ports and convert events to messages off the render path.

**Requirements**:
- Given available ports, should list them; given none, should report empty without raising.
- Given a continuous axis, should suppress duplicate values and rate-limit to ≤120 msg/s.
- Given a momentary button, should send press then release; given toggle, should flip only on press.
- Given a trigger in momentary or toggle mode, should behave like a button at the trigger threshold.
- Given a profile change, should reset toggle state; given a vanished port, should close it without crashing.

---

## Controller adapter core and mock backend

Shared polling driver that diffs snapshots into edges, plus a synthetic backend.

**Requirements**:
- Given a backend snapshot, should emit a normalized event only when a value meaningfully changes.
- Given no device, should report disconnected and attempt background reconnection.
- Given `GAMEPAD_BACKEND=mock`, should run the synthetic backend so UI/MIDI work without hardware.

---

## macOS controller backend

Real input via pyglet + the macOS GameController framework, adapted from lovepong.

**Requirements**:
- Given an 8BitDo/Switch-mode pad on macOS, should discover it and read all 23 controls' values.
- Given pyglet's controller quirks, should apply the lovepong compat shims (Switch Pro mappings, HID guard).
- Given a disconnect, should return no snapshot so the driver reconnects.
- Given the helper emits multiple snapshots before the UI drains, should apply only the newest snapshot.

---

## State store bridge

Thread-safe hand-off from the poll thread to the NiceGUI render loop.

**Requirements**:
- Given events on the poll thread, should queue them and fold them into current state when the UI drains.
- Given the UI, should expose current values, stick vectors, activity series, and live/connection state.
- Given no input or connection state changes, should avoid browser updates while preserving live feedback latency.

---

## Theme, assets, and app shell

Serve assets, apply the color system, and lay out the four regions and top bar.

**Requirements**:
- Given a theme choice (system/light/dark), should apply it, persist it, and swap the controller artwork.
- Given the top bar, should show connection state, MIDI output selector, Map Mode toggle, and profile selector.
- Given the transparent icon, should use it for header/app branding on a theme surface.

---

## Controller digital twin overlay

SVG overlay over the artwork with per-control hit regions and live state layers.

**Requirements**:
- Given a pressed button, should fill its region with translucent magenta; given selection, a purple outline.
- Given a stick vector outside the dead zone, should draw a direction triangle scaled by magnitude.
- Given Map Mode on, should let a click on a control select it and open the inspector.
- Given each d-pad direction, should be independently selectable and highlightable.

---

## Controls list and mapping inspector

The left list and right editor kept in sync with twin selection.

**Requirements**:
- Given a list or twin selection, should produce the same selected state and open the inspector.
- Given an inspector edit (type/channel/number/mode/range/curve/invert), should apply live and auto-save.
- Given 'Send test', should emit a representative message; given reset, should restore the control's default.

---

## Live input, activity, and system info panels

The three informational panels (PRD §12, §18, §19).

**Requirements**:
- Given arriving events, should show a green live dot and magenta activity bars.
- Given the lower-left panel, should be titled exactly 'Input Activity' with a rolling magenta/purple bar graph.
- Given the system info panel, should show polling rate and backends and no 'MIDI Thru' control.

---

## Profile menu actions

New, duplicate, rename, export, import, reset-to-defaults, delete.

**Requirements**:
- Given a profile action, should update storage atomically and refresh the selector.
- Given import of an invalid file, should show a non-blocking error and keep the current profile.

---

## Wiring, error states, and run verification

Compose the app, handle empty/error states, wire logging, and verify it launches.

**Requirements**:
- Given startup, should load settings + active profile, open the remembered MIDI port, and start polling.
- Given a controller or MIDI disconnect, should show a non-blocking state and never crash.
- Given a controller is connected before a readable input snapshot exists, should still show it as connected.
- Given `python -m app.main`, should launch the native window and render the twin.
