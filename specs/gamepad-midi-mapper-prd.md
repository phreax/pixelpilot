# Product Requirements Document — Gamepad MIDI Mapper

**Working title:** Gamepad MIDI Mapper  
**Platform:** Native desktop app  
**Primary stack:** Python + NiceGUI  
**Status:** MVP specification  
**Version:** 1.0

---

## 1. Product Summary

Gamepad MIDI Mapper is a small native desktop application for connecting a generic 8BitDo-style gamepad, visualizing its input state in real time, and mapping every controller input to MIDI messages.

The app presents a large digital twin of the connected controller. Physical input is immediately reflected on the digital twin using magenta overlays and directional indicators. A dedicated **MIDI Map Mode** allows the user to select any control visually and change its MIDI message type, channel, controller number, value range, and behavior.

The controller input layer already exists in another application and should be reused behind a simple adapter interface. The main scope of this product is the mapping model, MIDI output, state management, and polished NiceGUI interface.

---

## 2. Product Goals

### Primary goals

- Detect and display the connected gamepad.
- Show live input feedback on a controller digital twin.
- Convert controller buttons and axes into MIDI messages.
- Ship with a complete default MIDI CC mapping.
- Allow every mapping to be edited visually.
- Save mappings as reusable profiles.
- Provide a clean, modern native-app experience.

### Non-goals for the MVP

- Supporting multiple controllers simultaneously.
- Building a generic visual editor for arbitrary controller artwork.
- Supporting OSC, DMX, Art-Net, or other protocols.
- Cloud synchronization.
- Complex scripting, macros, or multi-step actions.
- MIDI input learning from external hardware.

---

## 3. Target Users

- VJs and projection-mapping artists.
- Musicians and live performers.
- TouchDesigner, Resolume, MadMapper, and Ableton Live users.
- Developers or artists using gamepads as expressive performance controllers.
- Users who need a simple bridge between a Bluetooth or wireless gamepad and MIDI-capable software.

---

## 4. Technical Stack

### Application

- **Python 3.12+**
- **NiceGUI**
- NiceGUI native mode or `pywebview`-based desktop packaging
- Existing gamepad/controller input module
- `mido`
- `python-rtmidi`
- JSON profile storage

### Recommended architecture

```text
Existing Controller Backend
          |
          v
Controller Adapter
          |
          v
Normalized Controller Events
          |
          +----------------------+
          |                      |
          v                      v
    UI State Store         MIDI Mapping Engine
          |                      |
          v                      v
 Digital Twin Updates       MIDI Output Port
```

The UI must never depend directly on raw controller button indices or platform-specific axis IDs.

---

## 5. Asset References

All application assets are stored in:

```text
assets/
```

Available files:

```text
assets/gamepad-icon-transparent.png
assets/gamepad-icons.png
assets/gamepad-stylized-dark.png
assets/gamepad-stylized-light.png
```

### Asset usage

#### App icon and header icon

Use:

```text
assets/gamepad-icon-transparent.png
```

This is the primary icon asset. It is a square transparent clipart icon without a background and should be used for:

- Application icon source.
- Header/navigation icon.
- Empty-state controller symbol.
- About screen branding.
- Packaging icon generation.

The app should apply its own light or dark surface behind the transparent icon rather than baking a background into the asset.

#### Main controller digital twin

Use the theme-specific controller artwork:

```text
assets/gamepad-stylized-light.png
assets/gamepad-stylized-dark.png
```

- `gamepad-stylized-light.png` is shown in the light theme.
- `gamepad-stylized-dark.png` is shown in the dark theme.
- The actual controller colors must remain visually consistent between themes.
- Only the surrounding background, shadow treatment, and supporting UI theme change.

#### Reference sheet

```text
assets/gamepad-icons.png
```

This file is a combined visual reference for the light and dark icon treatments. It is not required at runtime unless used in documentation or an About screen.

---

## 6. Visual Design Direction

The interface should feel:

- Modern.
- Minimal.
- Flat.
- High contrast where needed.
- Spacious.
- Professional rather than “gaming-themed.”
- Suitable for a creative tool used during live performance.

The controller is the hero element and should occupy the center of the interface.

### Design principles

- Use generous spacing.
- Avoid dense tables on the main screen.
- Use cards only where they create hierarchy.
- Keep borders subtle.
- Use purple for configuration and selection.
- Use magenta for live input feedback.
- Use green only for positive connection/status indicators.
- Do not recolor the controller between light and dark themes.

---

## 7. Color Scheme

### Primary accent

```text
Purple 600: #6D35E8
Purple 500: #7C4DFF
Purple 100: #EEE8FF
```

Usage:

- MIDI Map Mode toggle.
- Selected tabs.
- Primary buttons.
- Selected-control outline.
- Navigation icon.
- Focus rings.

### Live input accent

```text
Magenta 500: #F03BD3
Magenta 400: #FF54D8
Magenta Overlay: rgba(240, 59, 211, 0.38)
```

Usage:

- Pressed-button overlays.
- Active control glow.
- Input activity bars.
- Joystick direction triangles.
- Active trigger fill.

### Status colors

```text
Connected Green: #27C668
Warning Amber: #F4B740
Disconnected Red: #E65454
```

### Light theme

```text
App Background: #F5F6F8
Top Bar: #FFFFFF
Card Background: #FFFFFF
Secondary Surface: #FAFAFC
Primary Text: #171821
Secondary Text: #696B78
Border: #E5E6EC
Disabled: #B7B9C4
```

### Dark theme

```text
App Background: #111218
Top Bar: #171820
Card Background: #1B1C25
Secondary Surface: #22232D
Primary Text: #F5F5F8
Secondary Text: #A6A8B5
Border: #30313D
Disabled: #626472
```

### Shadows

Light theme:

```css
box-shadow: 0 8px 24px rgba(20, 22, 32, 0.08);
```

Dark theme:

```css
box-shadow: 0 10px 30px rgba(0, 0, 0, 0.28);
```

---

## 8. Main Application Layout

The main window contains four primary regions.

```text
+--------------------------------------------------------------+
| App Icon | Connected | MIDI Output | Map Mode | Profile | ☰ |
+-------------+------------------------------+-----------------+
| Controls    |                              | Mapping         |
| List        |      Controller Twin         | Inspector       |
|             |                              |                 |
+-------------+------------------------------+-----------------+
| Input Activity                 | System Info                 |
+--------------------------------------------------------------+
```

### Recommended initial window size

```text
1440 × 960 px
```

### Minimum window size

```text
1100 × 720 px
```

The layout should remain usable when resized, but the controller stage should preserve its aspect ratio.

---

## 9. Top Bar

The top bar contains:

- Transparent gamepad icon.
- Controller connection state.
- MIDI output selector.
- MIDI Map Mode toggle.
- Profile selector.
- Overflow/settings menu.

### Connection state

Connected state:

```text
● Connected
```

Disconnected state:

```text
● No Controller
```

Behavior:

- Green indicator when connected.
- Red or muted indicator when disconnected.
- Automatically reconnect when the controller becomes available.
- Keep the active profile loaded during disconnects.
- Do not show blocking modal dialogs for temporary disconnects.

### MIDI output selector

Dropdown listing available MIDI output ports.

Example:

```text
IAC Driver Bus 1
```

Requirements:

- Refresh automatically when MIDI ports change.
- Show an empty-state message if no output exists.
- Persist the selected output where possible.
- Disable MIDI sending when no output is selected.

### MIDI Map Mode

A prominent toggle:

```text
MIDI Map Mode
```

- Off: normal performance mode.
- On: visual mapping/edit mode.
- Purple indicates enabled.
- The currently selected controller control receives a purple outline.

### Profile selector

Dropdown examples:

```text
Default
Live Set
Producer Kit
```

Actions in profile menu:

- New profile.
- Duplicate.
- Rename.
- Export.
- Import.
- Reset to defaults.
- Delete.

---

## 10. Controls List

The left panel is titled:

```text
Controls
```

It provides a scrollable list of normalized controls.

Example items:

```text
Left Stick — X Axis
Left Stick — Y Axis
Right Stick — X Axis
Right Stick — Y Axis
A Button
B Button
X Button
Y Button
D Pad Up
D Pad Down
D Pad Left
D Pad Right
Left Shoulder
Right Shoulder
Left Trigger
Right Trigger
Left Stick Press
Right Stick Press
Minus
Plus
Home
Utility 1
Utility 2
```

Behavior:

- Selecting an item opens it in the mapping inspector.
- The selected item has a subtle purple-tinted background.
- Live input may briefly flash the corresponding item in magenta.
- Selecting from the list and selecting directly on the controller must produce the same state.

---

## 11. Controller Digital Twin

The controller artwork is the visual center of the application.

### Base image

Use:

```text
assets/gamepad-stylized-light.png
```

for the light theme and:

```text
assets/gamepad-stylized-dark.png
```

for the dark theme.

### Overlay implementation

Place an SVG overlay over the image using the same fixed coordinate system.

Recommended structure:

```html
<div class="controller-stage">
  <img class="controller-image" />
  <svg class="controller-overlay" viewBox="0 0 1000 700">
    <!-- hit areas -->
    <!-- live-input overlays -->
    <!-- selection outlines -->
    <!-- direction triangles -->
  </svg>
</div>
```

The SVG contains invisible hit regions and visible state layers.

### Overlay states

#### Idle

- No visible overlay.
- Control remains clickable in MIDI Map Mode.

#### Live button press

- Semi-transparent magenta fill.
- Optional short fade-out after release.
- No purple outline unless selected.

#### Selected mapping control

- Purple outline.
- Subtle purple glow.
- Selection remains visible until another control is selected.

#### Selected and active

- Purple outline.
- Magenta translucent fill.

### Joystick visualization

Each joystick shows:

- A magenta direction triangle.
- Triangle direction based on the current X/Y vector.
- Distance from center based on input magnitude.
- No triangle inside the configured dead zone.

Optional additional visualization:

- Soft circular magenta overlay proportional to magnitude.
- Small numeric value tooltip in debug mode.

### Trigger visualization

For analog triggers:

- Show a magenta fill proportional to trigger depth.
- Use normalized values from `0.0` to `1.0`.

### D-pad

Each direction must be independently selectable and highlighted:

- Up.
- Down.
- Left.
- Right.

---

## 12. Live Input Indicator

Above the controller, show a compact pill:

```text
● Live Input  ▮▮▮▮▯
```

Purpose:

- Confirms that controller events are arriving.
- Provides a quick activity visualization.
- Green status dot means the input stream is active.
- Magenta bars represent recent input magnitude or event activity.

This is not a MIDI monitor. It visualizes controller input.

---

## 13. Mapping Inspector

The right panel is titled:

```text
Mapping
```

It edits the selected normalized control.

### Common fields

- Selected control.
- Message type.
- MIDI channel.
- Message number.
- Mode.
- Minimum value.
- Maximum value.
- Reset control mapping.
- Delete or disable mapping.
- Send test message.

### Message types

MVP:

- MIDI CC.
- MIDI Note.

Possible future additions:

- Program Change.
- Pitch Bend.
- Aftertouch.
- NRPN.

---

## 14. Digital Button Mapping

Fields:

```text
Message Type: CC | Note
Channel: 1–16
CC / Note Number: 0–127
Mode: Momentary | Toggle
Press Value: 127
Release Value: 0
```

### Momentary

- Press sends the configured press value.
- Release sends the configured release value.

### Toggle

- First press sends the on value.
- Next press sends the off value.
- Release does not change the toggle state.

---

## 15. Analog Axis Mapping

Fields:

```text
Channel: 1–16
CC Number: 0–127
Input Minimum: -1.0
Input Maximum: 1.0
MIDI Minimum: 0
MIDI Maximum: 127
Dead Zone: 0.12
Invert: On | Off
Curve: Linear | Soft | Exponential
```

### Output conversion

```text
controller value
    -> dead-zone handling
    -> optional inversion
    -> response curve
    -> normalized range
    -> MIDI range
    -> integer 0–127
```

### Rate limiting

Analog MIDI messages should be throttled to avoid flooding the MIDI bus.

Recommended default:

```text
Maximum 120 messages per second per active axis
```

Only send when the resulting MIDI value changes.

---

## 16. Joystick Mapping

Each stick is represented by two independent mappings:

```text
Left Stick X
Left Stick Y
Right Stick X
Right Stick Y
```

Default:

- X axes are non-inverted.
- Y axes are inverted if required by the existing controller backend.
- Each axis uses its own MIDI CC.
- Both axes share the same MIDI channel unless customized.

Future optional directional mapping:

```text
Up
Down
Left
Right
```

This mode would send separate button-like messages when a threshold is crossed.

---

## 17. Default MIDI Map

All mappings use MIDI channel 1 by default.

| Control | Default MIDI |
|---|---:|
| Left Stick X | CC 16 |
| Left Stick Y | CC 17 |
| Right Stick X | CC 18 |
| Right Stick Y | CC 19 |
| A Button | CC 20 |
| B Button | CC 21 |
| X Button | CC 22 |
| Y Button | CC 23 |
| D-pad Up | CC 24 |
| D-pad Down | CC 25 |
| D-pad Left | CC 26 |
| D-pad Right | CC 27 |
| Left Stick Press | CC 28 |
| Right Stick Press | CC 29 |
| Left Shoulder | CC 30 |
| Right Shoulder | CC 31 |
| Left Trigger | CC 32 |
| Right Trigger | CC 33 |
| Minus | CC 34 |
| Plus | CC 35 |
| Home | CC 36 |
| Utility 1 | CC 37 |
| Utility 2 | CC 38 |

Button mappings default to:

```text
Mode: Momentary
Press Value: 127
Release Value: 0
```

---

## 18. Input Activity Panel

The lower-left card is titled exactly:

```text
Input Activity
```

Do not call it “MIDI Activity.”

It shows recent normalized controller activity:

- Button events.
- Axis magnitude changes.
- Trigger depth.
- Stick movement.

Recommended visualization:

- Rolling bar graph.
- Magenta active bars.
- Pale purple historical bars.
- Maximum history of roughly 5–10 seconds.

This panel is informational and does not require precise numerical labeling in the MVP.

---

## 19. System Info Panel

The lower-right card is titled:

```text
System Info
```

Example fields:

```text
Firmware: 1.0.0
Polling: 250 Hz
Controller Backend: Connected
MIDI Backend: RtMidi
```

The exact firmware value should only be shown when available from the controller backend.

No **MIDI Thru** control should appear in the MVP.

---

## 20. Data Model

### Normalized controller event

```python
from dataclasses import dataclass
from typing import Literal

@dataclass(slots=True)
class ControllerEvent:
    control_id: str
    event_type: Literal["button", "axis", "stick", "trigger"]
    value: float
    pressed: bool | None = None
    x: float | None = None
    y: float | None = None
    timestamp: float = 0.0
```

### Mapping definition

```python
from dataclasses import dataclass
from typing import Literal

@dataclass(slots=True)
class MidiMapping:
    control_id: str
    message_type: Literal["cc", "note"]
    channel: int
    number: int
    mode: Literal["momentary", "toggle", "continuous"]
    minimum: int = 0
    maximum: int = 127
    deadzone: float = 0.0
    invert: bool = False
    curve: Literal["linear", "soft", "exponential"] = "linear"
    enabled: bool = True
```

### Controller state

```python
@dataclass(slots=True)
class ControllerState:
    connected: bool
    controller_id: str | None
    controller_name: str | None
    battery_level: float | None
    active_values: dict[str, float]
```

---

## 21. Profile Storage

Profiles are stored locally as JSON.

Recommended location:

```text
~/.gamepad-midi-mapper/profiles/
```

Example:

```json
{
  "schema_version": 1,
  "profile_name": "Default",
  "controller": {
    "id": "8bitdo-2c",
    "name": "8BitDo Controller"
  },
  "midi_output": "IAC Driver Bus 1",
  "mappings": {
    "button_a": {
      "message_type": "cc",
      "channel": 1,
      "number": 20,
      "mode": "momentary",
      "minimum": 0,
      "maximum": 127,
      "enabled": true
    },
    "left_stick_x": {
      "message_type": "cc",
      "channel": 1,
      "number": 16,
      "mode": "continuous",
      "minimum": 0,
      "maximum": 127,
      "deadzone": 0.12,
      "invert": false,
      "curve": "linear",
      "enabled": true
    }
  }
}
```

Requirements:

- Auto-save mapping changes.
- Use atomic writes.
- Validate profiles before loading.
- Include a schema version.
- Preserve unknown future fields where practical.
- Recover gracefully from malformed JSON.

---

## 22. Controller Adapter Interface

The existing controller logic should be wrapped behind a small interface.

```python
from collections.abc import Callable

class ControllerAdapter:
    def start(self, on_event: Callable[[ControllerEvent], None]) -> None:
        ...

    def stop(self) -> None:
        ...

    def get_connected_controller(self) -> ControllerState:
        ...

    def reconnect(self) -> None:
        ...
```

The adapter is responsible for:

- Raw device discovery.
- Raw button and axis decoding.
- Platform-specific IDs.
- Normalization to stable control IDs.
- Connection and reconnection handling.

The NiceGUI layer should receive only normalized events.

---

## 23. Stable Control IDs

Use IDs such as:

```text
left_stick_x
left_stick_y
right_stick_x
right_stick_y
button_a
button_b
button_x
button_y
dpad_up
dpad_down
dpad_left
dpad_right
left_shoulder
right_shoulder
left_trigger
right_trigger
left_stick_press
right_stick_press
button_minus
button_plus
button_home
button_utility_1
button_utility_2
```

Raw platform-specific values must never be persisted in profiles.

---

## 24. MIDI Engine Requirements

The MIDI engine must:

- Open the selected MIDI output port.
- Reopen the port after device changes where possible.
- Convert normalized controller values to MIDI values.
- Support CC and Note messages.
- Apply mapping mode and value rules.
- Avoid duplicate continuous messages.
- Rate-limit axes.
- Send release messages for momentary mappings.
- Reset toggle state when a profile changes.
- Fail gracefully if the MIDI output disappears.

### Threading

Controller input may arrive outside the NiceGUI event loop.

Requirements:

- Protect shared state.
- Queue events into the UI loop.
- Keep MIDI output off the rendering path.
- Avoid blocking NiceGUI callbacks.

---

## 25. NiceGUI Implementation Notes

### Suggested file structure

```text
app/
├── main.py
├── assets/
│   ├── gamepad-icon-transparent.png
│   ├── gamepad-icons.png
│   ├── gamepad-stylized-dark.png
│   └── gamepad-stylized-light.png
├── controller/
│   ├── adapter.py
│   ├── events.py
│   └── control_ids.py
├── midi/
│   ├── engine.py
│   ├── transform.py
│   └── ports.py
├── profiles/
│   ├── defaults.py
│   ├── models.py
│   └── repository.py
├── ui/
│   ├── app_shell.py
│   ├── controller_twin.py
│   ├── mapping_panel.py
│   ├── controls_list.py
│   ├── activity_panel.py
│   └── theme.py
└── tests/
```

### Controller overlay

Preferred:

- SVG overlay.
- Responsive fixed `viewBox`.
- Pointer events on control hit regions.
- CSS classes for idle, active, and selected states.
- CSS custom properties for accent colors.

### Refresh strategy

- Event-driven updates for buttons.
- Target 30–60 FPS visual refresh for analog movement.
- MIDI output may run at a higher event rate than UI rendering.
- Do not force full-page NiceGUI rerenders on every input event.

---

## 26. Theme Behavior

The user may choose:

```text
System
Light
Dark
```

Theme selection persists locally.

### Light theme

Use:

```text
assets/gamepad-stylized-light.png
```

### Dark theme

Use:

```text
assets/gamepad-stylized-dark.png
```

The transparent icon remains the same:

```text
assets/gamepad-icon-transparent.png
```

Place it on the appropriate theme surface.

---

## 27. Error and Empty States

### No controller

- Dim the controller digital twin.
- Show `No Controller`.
- Keep mappings visible and editable.
- Offer a small retry action in the menu.
- Automatically reconnect in the background.

### No MIDI output

- Show `No MIDI Output`.
- Disable MIDI sending.
- Keep input visualization active.
- Mapping remains editable.

### Invalid profile

- Show a non-blocking error.
- Preserve the invalid file.
- Fall back to the default profile.

### MIDI send error

- Show a small toast.
- Close the failed port.
- Attempt recovery when the output becomes available again.

---

## 28. Accessibility and Interaction

- Full keyboard navigation for lists and form fields.
- Visible focus states using purple.
- Tooltips for icon-only controls.
- Minimum 40 px interactive targets.
- Do not communicate state through color alone.
- Maintain sufficient contrast in both themes.
- Support reduced-motion mode by disabling glow and fade animations.

---

## 29. Performance Requirements

- Input-to-visual feedback latency under 50 ms.
- Input-to-MIDI output latency under 20 ms where the backend permits.
- UI remains responsive at a 250 Hz controller polling rate.
- Analog value changes should not trigger complete layout recalculation.
- App startup target under 3 seconds on a modern desktop.
- Idle CPU usage should remain low.

---

## 30. Logging

Provide two modes:

### Normal mode

Log only:

- App startup.
- Controller connect/disconnect.
- MIDI output changes.
- Profile load/save failures.
- Unexpected exceptions.

### Debug mode

Additionally log:

- Raw normalized controller events.
- Generated MIDI messages.
- Polling rates.
- Dropped or rate-limited events.

Do not expose raw debug logging in the default UI.

---

## 31. Testing Requirements

### Unit tests

- MIDI range conversion.
- Dead-zone behavior.
- Axis inversion.
- Response curves.
- Momentary mapping.
- Toggle mapping.
- Profile serialization.
- Invalid profile handling.
- Stable control ID translation.

### Integration tests

- Controller event to visual state.
- Controller event to MIDI message.
- Profile change updates live mapping.
- MIDI device disconnect and reconnect.
- Controller disconnect and reconnect.

### Visual tests

- Overlay alignment at supported window sizes.
- Light and dark theme rendering.
- Selected/active state combinations.
- Joystick direction triangle behavior.

---

## 32. MVP Acceptance Criteria

The MVP is complete when:

1. A supported controller is detected and shown as connected.
2. The controller digital twin is visible using the supplied assets.
3. Pressing any supported button highlights the corresponding control in magenta.
4. Moving either joystick displays an accurate direction triangle.
5. D-pad directions highlight independently.
6. Analog triggers show proportional input.
7. Every supported input emits its default MIDI CC message.
8. The user can enable MIDI Map Mode and select a control visually.
9. The selected control is outlined in purple.
10. The mapping inspector can edit MIDI channel and CC/note number.
11. Stick axes can be mapped independently.
12. Updated mappings take effect without restarting.
13. Profiles persist between launches.
14. The selected MIDI output persists where available.
15. Controller or MIDI disconnection does not crash the application.
16. The lower-left panel is called **Input Activity**.
17. No **MIDI Thru** control is present.
18. Light and dark themes use the correct supplied controller assets.
19. The transparent icon is used for application and header branding.

---

## 33. Future Extensions

Potential post-MVP work:

- Multiple controllers.
- Per-controller profile auto-selection.
- OSC output.
- Virtual MIDI port creation.
- Mapping templates for Resolume, MadMapper, TouchDesigner, and Ableton.
- Multi-message mappings.
- Macros.
- Chorded button combinations.
- MIDI feedback.
- Generic controller artwork editor.
- Community profile sharing.
- Per-application automatic profile switching.
- Tray/menu-bar mode.
