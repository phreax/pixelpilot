"""MIDI mapping engine: normalized events -> MIDI messages (PRD §24).

Converts each :class:`ControllerEvent` through the active profile's mapping and sends
the result to the open output port. Handles momentary/toggle/continuous modes, per-axis
rate limiting, duplicate suppression, and graceful failure if the port disappears.

Thread-safety: input events may arrive while the UI swaps profiles/ports, so all shared
state is guarded by a single lock. MIDI sending happens here, off the render path.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from time import monotonic

from app.config import (
    AXIS_CONTINUOUS_STEP,
    AXIS_MAX_MSGS_PER_SEC,
    AXIS_RATE_LIMIT_BYPASS_STEPS,
    DPAD_CONTINUOUS_STEP,
)
from app.controller import control_ids
from app.controller.events import ControllerEvent
from app.midi import ports, transform
from app.midi.ports import MidiOut
from app.profiles.models import MidiMapping, Profile, normalize_mapping, normalize_profile

logger = logging.getLogger(__name__)

# Optional sink for the debug "generated MIDI" log / UI monitor (PRD §30).
MidiObserver = Callable[[str, str, int, int, int], None]  # (control_id, kind, channel, number, value)


class MidiEngine:
    def __init__(self, observer: MidiObserver | None = None) -> None:
        self._lock = threading.Lock()
        self._out: MidiOut | None = None
        self._port_name: str | None = None
        self._profile: Profile | None = None
        self._observer = observer
        # Per-control runtime state.
        self._toggle_on: dict[str, bool] = {}
        self._last_value: dict[str, int] = {}
        self._last_sent_at: dict[str, float] = {}
        self._digital_pressed: dict[str, bool] = {}
        self._dpad_values: dict[tuple[str, int, int], int] = {}
        self._axis_values: dict[tuple[str, int, int], int] = {}
        self._axis_filtered: dict[str, float] = {}
        self._axis_targets: dict[str, float] = {}

    # --- Port management --------------------------------------------------------

    def set_output(self, name: str | None, *, virtual: bool = False) -> bool:
        """Open ``name`` (closing any previous port). Returns True on success.

        With ``virtual`` true, create a virtual MIDI source other apps can subscribe to.
        """
        with self._lock:
            self._close_locked()
            if not name:
                self._port_name = None
                return False
            self._out = ports.open_output(name, virtual=virtual)
            self._port_name = name if self._out is not None else None
            if self._out is None:
                logger.warning("Could not open MIDI output %r (virtual=%s)", name, virtual)
            else:
                logger.info("MIDI output open: %r (virtual=%s)", name, virtual)
            return self._out is not None

    @property
    def output_name(self) -> str | None:
        return self._port_name

    def close(self) -> None:
        with self._lock:
            self._close_locked()

    # --- Profile management -----------------------------------------------------

    def set_profile(self, profile: Profile) -> None:
        """Swap the active profile and reset per-control runtime state (PRD §24)."""
        with self._lock:
            self._profile = normalize_profile(profile)
            self._toggle_on.clear()
            self._last_value.clear()
            self._last_sent_at.clear()
            self._digital_pressed.clear()
            self._dpad_values.clear()
            self._axis_values.clear()
            self._axis_filtered.clear()
            self._axis_targets.clear()

    def update_mapping(self, mapping: MidiMapping) -> None:
        """Apply a live edit; take effect without restart (PRD §32.12)."""
        with self._lock:
            mapping = normalize_mapping(mapping)
            if self._profile is not None:
                self._profile.mappings[mapping.control_id] = mapping
                self._toggle_on.pop(mapping.control_id, None)
                self._last_value.pop(mapping.control_id, None)
                self._digital_pressed.pop(mapping.control_id, None)
                self._dpad_values.clear()
                self._axis_values.clear()
                self._axis_filtered.pop(mapping.control_id, None)
                self._axis_targets.pop(mapping.control_id, None)

    # --- Event handling ---------------------------------------------------------

    def handle_event(self, event: ControllerEvent) -> None:
        """Convert one controller event to MIDI and send it (best-effort)."""
        with self._lock:
            if self._profile is None:
                return
            mapping = self._profile.mappings.get(event.control_id)
            if mapping is None or not mapping.enabled:
                return
            outcome = self._resolve_locked(event, mapping)
            if outcome is None:
                return
            value = outcome
            self._send_locked(mapping, value)

    def tick(self) -> None:
        """Advance smoothed axis outputs while raw input is stable."""
        with self._lock:
            if self._profile is None or not self._axis_targets:
                return
            for control_id, target in list(self._axis_targets.items()):
                mapping = self._profile.mappings.get(control_id)
                if mapping is None or not mapping.enabled or mapping.mode == "continuous":
                    self._axis_targets.pop(control_id, None)
                    continue
                smoothing = self._axis_smoothing(mapping)
                if smoothing <= 0.0:
                    self._axis_targets.pop(control_id, None)
                    continue
                value, settled = self._resolve_smoothed_axis_locked(target, mapping, smoothing)
                if self._last_value.get(control_id) == value:
                    if settled:
                        self._axis_targets.pop(control_id, None)
                    continue
                if self._rate_limited_locked(control_id):
                    continue
                self._send_locked(mapping, value)
                if settled:
                    self._axis_targets.pop(control_id, None)

    def _resolve_locked(
        self, event: ControllerEvent, mapping: MidiMapping
    ) -> int | None:
        """Return the MIDI value to send, or None to suppress. Assumes lock held."""
        cid = event.control_id
        if event.event_type == "button":
            pressed = bool(event.pressed)
            if mapping.mode == "continuous" and self._is_dpad_control(cid):
                return self._resolve_dpad_continuous_locked(pressed, mapping)
            previous = self._digital_pressed.get(cid)
            if previous == pressed or (previous is None and not pressed):
                return None
            self._digital_pressed[cid] = pressed
            if mapping.mode == "toggle":
                if not pressed:
                    return None  # toggle changes only on press
                state = not self._toggle_on.get(cid, False)
                self._toggle_on[cid] = state
                return int(mapping.maximum if state else mapping.minimum)
            return transform.button_to_midi(pressed, mapping)

        if event.event_type == "trigger":
            if mapping.mode != "continuous":
                return self._resolve_threshold_locked(event, mapping)
            value = transform.trigger_to_midi(event.value, mapping)
        else:
            if mapping.mode == "continuous":
                return self._resolve_axis_continuous_locked(event.value, mapping)
            value = self._resolve_axis_momentary_locked(event.value, mapping)

        if self._last_value.get(cid) == value:
            return None  # suppress duplicate continuous messages
        bypass_rate_limit = (
            event.event_type == "axis"
            and self._axis_smoothing(mapping) <= 0.0
            and self._axis_rate_limit_bypass_locked(mapping, value)
        )
        if self._rate_limited_locked(cid, bypass=bypass_rate_limit):
            return None
        return value

    def _resolve_dpad_continuous_locked(
        self, pressed: bool, mapping: MidiMapping
    ) -> int | None:
        if not pressed:
            return None
        direction = control_ids.DPAD_DIRECTION_SIGN.get(mapping.control_id)
        if direction is None:
            return None
        key = self._dpad_key(mapping)
        current = self._dpad_values.get(key, self._mapping_midpoint(mapping))
        lo, hi = sorted((int(mapping.minimum), int(mapping.maximum)))
        value = max(lo, min(hi, current + (direction * DPAD_CONTINUOUS_STEP)))
        if value == current:
            return None
        self._dpad_values[key] = value
        return value

    def _resolve_axis_continuous_locked(
        self, raw: float, mapping: MidiMapping
    ) -> int | None:
        self._axis_targets.pop(mapping.control_id, None)
        value = transform.apply_deadzone(raw, mapping.deadzone)
        if mapping.invert:
            value = -value
        if value == 0.0:
            return None
        key = self._midi_value_key(mapping)
        current = self._axis_values.get(key, self._mapping_midpoint(mapping))
        direction = 1 if value > 0 else -1
        lo, hi = sorted((int(mapping.minimum), int(mapping.maximum)))
        next_value = max(lo, min(hi, current + (direction * AXIS_CONTINUOUS_STEP)))
        if next_value == current:
            return None
        self._axis_values[key] = next_value
        return next_value

    def _resolve_axis_momentary_locked(self, raw: float, mapping: MidiMapping) -> int:
        target = self._clamp_axis_raw(raw)
        smoothing = self._axis_smoothing(mapping)
        if smoothing <= 0.0:
            self._axis_targets.pop(mapping.control_id, None)
            self._axis_filtered[mapping.control_id] = target
            return transform.axis_to_midi(target, mapping)
        self._axis_targets[mapping.control_id] = target
        value, settled = self._resolve_smoothed_axis_locked(target, mapping, smoothing)
        if settled:
            self._axis_targets.pop(mapping.control_id, None)
        return value

    def _resolve_threshold_locked(
        self, event: ControllerEvent, mapping: MidiMapping
    ) -> int | None:
        cid = event.control_id
        pressed = event.value >= 0.5
        if self._digital_pressed.get(cid, False) == pressed:
            return None
        self._digital_pressed[cid] = pressed
        if mapping.mode == "toggle":
            if not pressed:
                return None
            state = not self._toggle_on.get(cid, False)
            self._toggle_on[cid] = state
            return int(mapping.maximum if state else mapping.minimum)
        return transform.button_to_midi(pressed, mapping)

    def _rate_limited_locked(self, control_id: str, *, bypass: bool = False) -> bool:
        now = monotonic()
        last = self._last_sent_at.get(control_id, 0.0)
        if not bypass and now - last < 1.0 / AXIS_MAX_MSGS_PER_SEC:
            return True
        self._last_sent_at[control_id] = now
        return False

    def _resolve_smoothed_axis_locked(
        self, target: float, mapping: MidiMapping, smoothing: float
    ) -> tuple[int, bool]:
        filtered, settled = self._advance_axis_filter_locked(
            mapping.control_id, target, smoothing
        )
        return transform.axis_to_midi(filtered, mapping), settled

    def _advance_axis_filter_locked(
        self, control_id: str, target: float, smoothing: float
    ) -> tuple[float, bool]:
        target = self._clamp_axis_raw(target)
        previous = self._axis_filtered.get(control_id, 0.0)
        filtered = (previous * smoothing) + (target * (1.0 - smoothing))
        if abs(filtered - target) <= 0.002:
            filtered = target
            settled = True
        else:
            settled = False
        self._axis_filtered[control_id] = filtered
        return filtered, settled

    @staticmethod
    def _axis_smoothing(mapping: MidiMapping) -> float:
        return max(0.0, min(0.95, float(mapping.smoothing)))

    @staticmethod
    def _clamp_axis_raw(raw: float) -> float:
        return max(-1.0, min(1.0, float(raw)))

    def _axis_rate_limit_bypass_locked(self, mapping: MidiMapping, value: int) -> bool:
        previous = self._last_value.get(mapping.control_id)
        if previous is None:
            return False
        if value in {
            int(mapping.minimum),
            self._mapping_midpoint(mapping),
            int(mapping.maximum),
        }:
            return True
        return abs(value - previous) >= AXIS_RATE_LIMIT_BYPASS_STEPS

    @staticmethod
    def _is_dpad_control(control_id: str) -> bool:
        return control_id in control_ids.DPAD_DIRECTIONS

    @staticmethod
    def _mapping_midpoint(mapping: MidiMapping) -> int:
        return int(round((int(mapping.minimum) + int(mapping.maximum)) / 2))

    @staticmethod
    def _dpad_key(mapping: MidiMapping) -> tuple[str, int, int]:
        return MidiEngine._midi_value_key(mapping)

    @staticmethod
    def _midi_value_key(mapping: MidiMapping) -> tuple[str, int, int]:
        channel = max(0, min(15, mapping.channel - 1))
        number = max(0, min(127, mapping.number))
        return (mapping.message_type, channel, number)

    def _send_locked(self, mapping: MidiMapping, value: int) -> None:
        self._last_value[mapping.control_id] = value
        channel = max(0, min(15, mapping.channel - 1))  # 1..16 -> 0..15
        number = max(0, min(127, mapping.number))
        value = max(0, min(127, value))
        if self._observer is not None:
            self._observer(mapping.control_id, mapping.message_type, channel, number, value)
        if self._out is None:
            return
        try:
            self._out.send(self._build_message(mapping, channel, number, value))
        except Exception as exc:  # port vanished mid-send (PRD §27)
            logger.warning("MIDI send failed, closing port: %s", exc)
            self._close_locked()

    @staticmethod
    def _build_message(mapping: MidiMapping, channel: int, number: int, value: int):
        import mido

        if mapping.message_type == "note":
            kind = "note_on" if value > 0 else "note_off"
            return mido.Message(kind, channel=channel, note=number, velocity=value)
        return mido.Message("control_change", channel=channel, control=number, value=value)

    def send_test(self, mapping: MidiMapping) -> None:
        """Emit a representative message for the mapping (PRD §13 'Send test')."""
        with self._lock:
            self._send_locked(mapping, mapping.maximum)

    # --- Internal ---------------------------------------------------------------

    def _close_locked(self) -> None:
        if self._out is not None:
            try:
                self._out.close()
            except Exception:
                pass
        self._out = None
