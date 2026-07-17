# PixelPilot

A small, playful macOS app for turning a gamepad into a MIDI controller.

It shows a live digital twin of the controller, lights up the controls as you play,
and sends MIDI CC or Note messages to creative tools like TouchDesigner, Resolume,
MadMapper, Ableton Live, Synesthesia, and friends.

![PixelPilot screenshot](assets/screenshot.png)

## What It Does

- Detects a connected gamepad and keeps trying to reconnect if it drops.
- Shows live input on a controller twin: purple for selected controls, magenta for
  live input.
- Creates a virtual MIDI source named `PixelPilot <controller name>`, for example
  `PixelPilot 8BitDo 2C`.
- Ships with a complete default CC map for sticks, buttons, D-pad, triggers, and
  system buttons.
- Lets you edit mappings in MIDI Map Mode and save reusable JSON profiles.
- Includes a mock backend for UI work without hardware.

## Tested Controllers

Currently tested on macOS with:

- 8BitDo 2C Bluetooth controller

Other controllers may work if macOS exposes them through the GameController framework
or through the fallback pyglet backend, but they have not been verified yet.

## Requirements

- macOS
- Python 3.12+
- A MIDI-capable target app if you want to use the output, for example Ableton Live,
  Synesthesia, TouchDesigner, Resolume, or MadMapper

The app is macOS-first. The current hardware path is only tested on macOS.

## Setup

Create a virtual environment and install the dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the app:

```bash
python -m app.main
```

If you installed the package in editable mode, you can also run:

```bash
pip install -e .
pixelpilot
```

For UI testing without a controller:

```bash
GAMEPAD_BACKEND=mock python -m app.main
```

## Basic Use

1. Connect the controller before or after launching the app.
2. Open your target software and select the `PixelPilot <controller name>` MIDI input.
3. Move a stick or press a button. The controller twin should light up and MIDI should
   be sent immediately.
4. Turn on MIDI Map Mode to select controls on the controller image.
5. Edit the selected control in the Mapping panel.

Digital controls support momentary and toggle behavior. Sticks are continuous CC
controls. Triggers can be continuous, momentary, or toggle, with dead zone, invert,
curve, and value-range settings available where they apply.

## Profiles

Profiles are saved outside the repository so they survive app updates:

```text
~/.pixelpilot/profiles
```

The default profile maps every control to MIDI channel 1 with CC numbers 16-38.

## Troubleshooting

If the controller is visible but input does not move:

- Make sure the app window is active.
- Try disconnecting and reconnecting the controller.
- Use the menu action `Retry controller`.
- Run with debug logging:

```bash
GAMEPAD_DEBUG=1 python -m app.main
```

If you only want to check the UI, use the mock backend:

```bash
GAMEPAD_BACKEND=mock python -m app.main
```

## Development

Run the tests:

```bash
.venv/bin/pytest
```

Compile-check the Python files:

```bash
python -m compileall app tests scripts
```

The controller artwork and app screenshot live in `assets/`.

## Status

PixelPilot is an MVP. It is currently tested with one controller model on macOS; other
controllers may need calibration or backend fixes.

## Credits

Project workflow and agent guidance are organized with
[AIDD](https://github.com/paralleldrive/aidd) by Parallel Drive.

## License

MIT. See [LICENSE](LICENSE).
