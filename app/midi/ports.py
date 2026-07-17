"""MIDI output port discovery and opening (PRD §9, §24).

Thin wrapper over ``mido`` so the rest of the app never imports it directly and the
backend can be swapped/mocked. All calls fail soft: a missing MIDI backend yields an
empty port list rather than an exception.
"""

from __future__ import annotations

from typing import Protocol


class MidiOut(Protocol):
    """The subset of a mido output port the engine relies on."""

    def send(self, message: object) -> None: ...
    def close(self) -> None: ...


def list_output_ports() -> list[str]:
    """Return available MIDI output port names, or [] if none/unavailable."""
    try:
        import mido

        return list(mido.get_output_names())
    except Exception:
        return []


def open_output(name: str, *, virtual: bool = False) -> MidiOut | None:
    """Open an output port, or return None if it can't be opened.

    When ``virtual`` is true, create a new virtual MIDI source named ``name`` that
    other applications can subscribe to (CoreMIDI on macOS via python-rtmidi).
    """
    if not name:
        return None
    try:
        import mido

        return mido.open_output(name, virtual=virtual)
    except Exception:
        return None
