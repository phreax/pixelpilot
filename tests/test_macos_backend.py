"""Unit tests for macOS GameController backend helpers."""

from __future__ import annotations

from app.controller import macos_backend


class FakeDate:
    requested: list[float] = []

    @classmethod
    def dateWithTimeIntervalSinceNow_(cls, seconds: float) -> str:
        cls.requested.append(seconds)
        return "deadline"


class FakeRunLoop:
    ran_until: list[object] = []

    @classmethod
    def currentRunLoop(cls) -> "FakeRunLoop":
        return cls()

    def runUntilDate_(self, deadline: object) -> None:
        self.ran_until.append(deadline)


class FakeGC:
    @staticmethod
    def controllers() -> list[str]:
        return ["controller"]


def test_controllers_pumps_current_run_loop(monkeypatch):
    FakeDate.requested.clear()
    FakeRunLoop.ran_until.clear()
    monkeypatch.setattr(macos_backend, "_NSDate", FakeDate)
    monkeypatch.setattr(macos_backend, "_NSRunLoop", FakeRunLoop)

    assert macos_backend._controllers(FakeGC) == ["controller"]
    assert FakeDate.requested == [0.001]
    assert FakeRunLoop.ran_until == ["deadline"]


def test_backend_handles_helper_connection_and_snapshot():
    backend = macos_backend.MacOSGameControllerBackend()
    backend._handle_message_line(
        b'{"kind":"connection","payload":{"connected":true,'
        b'"controller_name":"8BitDo","battery_level":0.5}}'
    )
    backend._handle_message_line(
        b'{"kind":"snapshot","payload":{"button_a":1.0}}'
    )

    assert backend._snapshot == {"button_a": 1.0}
    state = backend.describe()
    assert state.connected
    assert state.controller_name == "8BitDo"
    assert state.battery_level == 0.5


def test_backend_clears_snapshot_on_disconnect():
    backend = macos_backend.MacOSGameControllerBackend()
    backend._snapshot = {"button_a": 1.0}
    backend._connection.connected = True
    backend._handle_message_line(b'{"kind":"connection","payload":{"connected":false}}')

    assert backend.poll() is None
    assert not backend.describe().connected


def test_backend_drain_coalesces_stale_snapshot_lines(monkeypatch):
    class FakeStdout:
        @staticmethod
        def fileno() -> int:
            return 7

    class FakeProcess:
        stdout = FakeStdout()

        @staticmethod
        def poll() -> None:
            return None

    chunks = [
        b'{"kind":"snapshot","payload":{"button_a":0.0}}\n'
        b'{"kind":"snapshot","payload":{"button_a":1.0}}\n',
        b"",
    ]
    select_results = [[7], []]

    backend = macos_backend.MacOSGameControllerBackend()
    backend._process = FakeProcess()  # type: ignore[assignment]
    handled: list[bytes] = []
    monkeypatch.setattr(macos_backend.select, "select", lambda *_args: (select_results.pop(0), [], []))
    monkeypatch.setattr(macos_backend.os, "read", lambda *_args: chunks.pop(0))
    monkeypatch.setattr(backend, "_handle_message_line", handled.append)

    backend._drain_messages()

    assert handled == [b'{"kind":"snapshot","payload":{"button_a":1.0}}']
