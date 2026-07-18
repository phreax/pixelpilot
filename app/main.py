"""Composition root: wire the layers, serve assets, and run the native window (PRD §25).

Startup: load settings + active profile, create the virtual MIDI device, and wire the
controller adapter. The UI shell drives controller polling from its timer so macOS
GameController reads happen on the app's main-loop path. Controller events fan out to
the MIDI engine (send) and the state store (UI).

Hardware/services are created in ``on_startup`` (fires once when the server starts) —
NOT at import time — because NiceGUI native re-imports this module in a subprocess, and
we must not open MIDI ports or controller adapters twice.
"""

from __future__ import annotations

import logging
import os

from nicegui import app, ui

from app import config, settings_store
from app.controller.events import ControllerEvent
from app.controller.factory import create_adapter
from app.midi.dispatcher import MidiDispatcher
from app.midi.engine import MidiEngine
from app.profiles import repository
from app.state.store import ConnectionState, StateStore
from app.ui.app_shell import GamepadMapperUI

# Shared services, created once in on_startup and read by the page.
_svc: dict = {}


def _configure_logging(debug: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def build_app() -> None:
    """Register the page + lifecycle hooks. Safe to run in any process."""
    settings = settings_store.load_settings()
    debug = bool(settings.get("debug")) or os.environ.get("GAMEPAD_DEBUG") == "1"
    _configure_logging(debug)
    repository.ensure_default_profile()
    app.add_static_files("/assets", str(config.ASSETS_DIR))

    @ui.page("/")
    def index() -> None:
        if not _svc:  # startup hook not run yet (should not happen)
            ui.label("Starting…")
            return
        GamepadMapperUI(
            store=_svc["store"], engine=_svc["engine"], adapter=_svc["adapter"],
            settings=_svc["settings"], backend_name=_svc["backend"],
        ).build()

    def _startup() -> None:
        if _svc:  # guard: initialize hardware exactly once
            return
        logging.getLogger(__name__).info("%s starting", config.APP_NAME)
        store = StateStore()
        midi_log = logging.getLogger("app.midi")
        input_log = logging.getLogger("app.input")

        def observe(control_id: str, kind: str, channel: int, number: int, value: int) -> None:
            store.set_output_value(control_id, value)
            if debug:
                midi_log.debug("send %s ch=%d num=%d val=%d", kind, channel + 1, number, value)

        engine = MidiEngine(observer=observe)
        dispatcher = MidiDispatcher(engine)
        dispatcher.start()
        app_log = logging.getLogger(__name__)

        def set_virtual_output(controller_name: str | None = None) -> None:
            port_name = config.virtual_port_name(controller_name)
            if engine.output_name == port_name:
                return
            if not engine.set_output(port_name, virtual=True):
                app_log.warning("virtual MIDI port %r could not be created", port_name)

        set_virtual_output()

        def on_connection(state: ConnectionState) -> None:
            store.set_connection(state)
            if state.connected:
                set_virtual_output(state.controller_name)

        adapter, backend_name = create_adapter(
            settings.get("controller_backend", "auto"),
            on_connection=on_connection,
        )

        def on_event(event: ControllerEvent) -> None:
            store.push_event(event)      # UI bridge
            dispatcher.handle_event(event)
            if debug:
                input_log.debug("event %s=%.3f pressed=%s",
                                event.control_id, event.value, event.pressed)

        adapter.start(on_event)
        _svc.update(store=store, engine=engine, adapter=adapter,
                    dispatcher=dispatcher, settings=settings, backend=backend_name)

    def _shutdown() -> None:
        if _svc:
            _svc["adapter"].stop()
            _svc["dispatcher"].close()
            _svc["engine"].close()

    app.on_startup(_startup)
    app.on_shutdown(_shutdown)


def main() -> None:
    build_app()
    ui.run(
        native=True,
        title=config.APP_NAME,
        window_size=(config.WINDOW_WIDTH, config.WINDOW_HEIGHT),
        reload=False,
        show=True,
    )


# NiceGUI native re-imports the module in the UI subprocess, so run on import too.
if __name__ in {"__main__", "__mp_main__"}:
    main()
