"""Performance-oriented tests for the macOS GameController helper."""

from __future__ import annotations

from app.controller.macos_backend import _worker_pump_seconds


def test_worker_pump_delay_backs_off_when_snapshot_is_idle():
    assert _worker_pump_seconds(connected=True, changed=True) < _worker_pump_seconds(
        connected=True,
        changed=False,
    )
    assert _worker_pump_seconds(connected=True, changed=False) < _worker_pump_seconds(
        connected=False,
        changed=False,
    )
