"""Integration tests for the MIDI engine using a fake output port (epic task 6)."""

from __future__ import annotations

import time

from app.controller.events import ControllerEvent
from app.midi.engine import MidiEngine
from app.profiles.defaults import default_profile
from app.profiles.models import MidiMapping


class FakePort:
    def __init__(self) -> None:
        self.sent: list[object] = []

    def send(self, message: object) -> None:
        self.sent.append(message)

    def close(self) -> None:
        pass


def engine_with_port() -> tuple[MidiEngine, FakePort]:
    engine = MidiEngine()
    port = FakePort()
    engine._out = port  # inject fake port directly for the test
    engine._port_name = "Fake"
    engine.set_profile(default_profile())
    return engine, port


def test_observer_receives_control_id_and_output_value():
    observed: list[tuple[str, str, int, int, int]] = []
    engine = MidiEngine(observer=lambda *args: observed.append(args))
    engine.set_profile(default_profile())

    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))

    assert observed == [("button_a", "cc", 0, 20, 127)]


def test_momentary_button_sends_press_and_release():
    engine, port = engine_with_port()
    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))
    engine.handle_event(ControllerEvent("button_a", "button", 0.0, pressed=False))
    values = [m.value for m in port.sent]
    assert values == [127, 0]


def test_toggle_flips_only_on_press():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("button_a", "cc", channel=1, number=20, mode="toggle"))
    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))   # on
    engine.handle_event(ControllerEvent("button_a", "button", 0.0, pressed=False))  # ignored
    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))   # off
    assert [m.value for m in port.sent] == [127, 0]


def test_duplicate_continuous_values_are_suppressed():
    engine, port = engine_with_port()
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))
    assert len(port.sent) == 1  # second identical value suppressed


def test_axis_one_step_change_is_sent_after_rate_window():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("left_stick_x", "cc", number=16, mode="momentary", deadzone=0.0))

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))
    time.sleep(0.01)
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.02))

    assert [m.value for m in port.sent] == [64, 65]


def test_rate_limit_drops_rapid_small_changes():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("left_stick_x", "cc", number=16, mode="momentary", deadzone=0.0))

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.08))  # immediate small move -> limited

    assert len(port.sent) == 1


def test_fast_axis_jump_bypasses_rate_limit():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("left_stick_x", "cc", number=16, mode="momentary", deadzone=0.0))

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 1.0))

    assert [m.value for m in port.sent] == [64, 127]


def test_axis_smoothing_is_mapping_configurable():
    engine, port = engine_with_port()
    engine.update_mapping(
        MidiMapping(
            "left_stick_x",
            "cc",
            number=16,
            mode="momentary",
            deadzone=0.0,
            smoothing=0.8,
        )
    )

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 1.0))
    time.sleep(0.01)
    engine.tick()

    values = [m.value for m in port.sent]
    assert values[0] == 76
    assert 76 < values[-1] < 127


def test_axis_smoothing_settles_to_center_after_release():
    engine, port = engine_with_port()
    engine.update_mapping(
        MidiMapping(
            "left_stick_x",
            "cc",
            number=16,
            mode="momentary",
            deadzone=0.0,
            smoothing=0.5,
        )
    )

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 1.0))
    for _ in range(8):
        time.sleep(0.01)
        engine.tick()
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))
    for _ in range(12):
        time.sleep(0.01)
        engine.tick()

    assert port.sent[-1].value == 64


def test_axis_smoothing_can_be_disabled_per_mapping():
    engine, port = engine_with_port()
    engine.update_mapping(
        MidiMapping(
            "left_stick_x",
            "cc",
            number=16,
            mode="momentary",
            deadzone=0.0,
            smoothing=0.0,
        )
    )

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 1.0))
    time.sleep(0.01)
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))

    assert [m.value for m in port.sent] == [127, 64]


def test_axis_continuous_mode_steps_from_midpoint():
    engine, port = engine_with_port()
    engine.update_mapping(
        MidiMapping(
            "left_stick_x",
            "cc",
            number=16,
            mode="continuous",
            deadzone=0.0,
            smoothing=0.0,
        )
    )

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 1.0))
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 1.0))
    engine.handle_event(ControllerEvent("left_stick_x", "axis", -1.0))

    assert [m.value for m in port.sent] == [65, 66, 65]


def test_axis_continuous_mode_ignores_center():
    engine, port = engine_with_port()
    engine.update_mapping(
        MidiMapping(
            "left_stick_x",
            "cc",
            number=16,
            mode="continuous",
            deadzone=0.0,
            smoothing=0.0,
        )
    )

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))

    assert port.sent == []


def test_axis_continuous_mode_release_does_not_step_with_smoothing():
    engine, port = engine_with_port()
    engine.update_mapping(
        MidiMapping(
            "left_stick_x",
            "cc",
            number=16,
            mode="continuous",
            deadzone=0.0,
            smoothing=0.9,
        )
    )

    engine.handle_event(ControllerEvent("left_stick_x", "axis", 1.0))
    engine.handle_event(ControllerEvent("left_stick_x", "axis", 0.0))

    assert [m.value for m in port.sent] == [65]


def test_disabled_mapping_sends_nothing():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("button_a", "cc", number=20, enabled=False))
    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))
    assert port.sent == []


def test_note_mapping_emits_note_messages():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("button_a", "note", channel=1, number=60, mode="momentary"))
    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))
    engine.handle_event(ControllerEvent("button_a", "button", 0.0, pressed=False))
    assert port.sent[0].type == "note_on"
    assert port.sent[1].type == "note_off"


def test_profile_change_resets_toggle_state():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("button_a", "cc", number=20, mode="toggle"))
    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))  # on
    engine.set_profile(default_profile())  # reset
    engine.update_mapping(MidiMapping("button_a", "cc", number=20, mode="toggle"))
    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))  # on again
    assert [m.value for m in port.sent] == [127, 127]


def test_momentary_trigger_sends_only_threshold_edges():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("left_trigger", "cc", number=32, mode="momentary"))

    engine.handle_event(ControllerEvent("left_trigger", "trigger", 0.1))
    engine.handle_event(ControllerEvent("left_trigger", "trigger", 0.7))
    engine.handle_event(ControllerEvent("left_trigger", "trigger", 0.9))
    engine.handle_event(ControllerEvent("left_trigger", "trigger", 0.2))

    assert [m.value for m in port.sent] == [127, 0]


def test_toggle_trigger_flips_only_on_threshold_press():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("right_trigger", "cc", number=33, mode="toggle"))

    engine.handle_event(ControllerEvent("right_trigger", "trigger", 0.8))
    engine.handle_event(ControllerEvent("right_trigger", "trigger", 0.2))
    engine.handle_event(ControllerEvent("right_trigger", "trigger", 0.9))

    assert [m.value for m in port.sent] == [127, 0]


def test_repeated_momentary_button_press_is_ignored_until_release():
    engine, port = engine_with_port()

    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))
    engine.handle_event(ControllerEvent("button_a", "button", 1.0, pressed=True))
    engine.handle_event(ControllerEvent("button_a", "button", 0.0, pressed=False))

    assert [m.value for m in port.sent] == [127, 0]


def test_default_dpad_continuous_pair_steps_from_midpoint():
    engine, port = engine_with_port()

    engine.handle_event(ControllerEvent("dpad_up", "button", 1.0, pressed=True))
    engine.handle_event(ControllerEvent("dpad_up", "button", 1.0, pressed=True))
    engine.handle_event(ControllerEvent("dpad_down", "button", 1.0, pressed=True))

    assert [(m.control, m.value) for m in port.sent] == [(24, 65), (24, 66), (24, 65)]


def test_dpad_can_be_mapped_separately_by_cc_number():
    engine, port = engine_with_port()
    engine.update_mapping(MidiMapping("dpad_down", "cc", number=25, mode="continuous"))

    engine.handle_event(ControllerEvent("dpad_up", "button", 1.0, pressed=True))
    engine.handle_event(ControllerEvent("dpad_down", "button", 1.0, pressed=True))

    assert [(m.control, m.value) for m in port.sent] == [(24, 65), (25, 63)]
