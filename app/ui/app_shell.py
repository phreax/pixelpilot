"""Application shell: top bar, four-region layout, timers, and wiring (PRD §8, §9).

This is the one place that holds shared UI state (selected control, Map Mode, active
profile) and connects the presentation components to the state store, MIDI engine, and
controller adapter. Components stay logic-free; the shell owns the flow.
"""

from __future__ import annotations

import logging

from nicegui import ui

from app import config
from app.controller import control_ids
from app.controller.adapter import PollingControllerAdapter
from app.controller.events import ControllerEvent
from app.midi.engine import MidiEngine
from app.profiles import repository
from app.profiles.defaults import default_mapping, default_profile
from app.profiles.models import MidiMapping, Profile, normalize_mapping
from app.state.store import ConnectionState, StateStore
from app.ui import theme
from app.ui.controller_twin import ControllerTwin
from app.ui.controls_list import ControlsList
from app.ui.mapping_panel import MappingPanel
from app.ui.panels import InputActivity, LiveInputPill, SystemInfo

logger = logging.getLogger(__name__)


class GamepadMapperUI:
    def __init__(
        self,
        *,
        store: StateStore,
        engine: MidiEngine,
        adapter: PollingControllerAdapter,
        settings: dict,
        backend_name: str,
    ) -> None:
        self._store = store
        self._engine = engine
        self._adapter = adapter
        self._settings = settings
        self._backend_name = backend_name

        self._theme_mode = settings.get("theme", "system")
        self._profile: Profile = repository.load_profile(settings.get("active_profile", "Default"))
        self._selected: str | None = None
        self._map_mode = False
        self._learning = False

        self._engine.set_profile(self._profile)

        # Components.
        self._twin = ControllerTwin(
            store, on_select=self.select_control,
            get_selected=lambda: self._selected, get_map_mode=lambda: self._map_mode,
        )
        self._controls = ControlsList(
            store, on_select=self.select_control, get_selected=lambda: self._selected,
        )
        self._mapping = MappingPanel(
            get_mapping=self._profile.get,
            on_change=self.on_mapping_changed,
            on_select=self.select_control,
            on_test=self._engine.send_test,
            on_learn=self.start_learn,
            on_reset=self.reset_mapping,
            on_delete=self.toggle_disable_mapping,
        )
        self._sysinfo = SystemInfo(
            store, lambda: SystemInfo.default_info(store, self._backend_name, "RtMidi"),
        )
        self._live = LiveInputPill(store)
        self._activity = InputActivity(
            store, on_select=self.select_control, get_selected=lambda: self._selected,
        )

        self._conn_pill: ui.html | None = None
        self._output_status: ui.html | None = None
        self._map_toggle: ui.switch | None = None
        self._dark: ui.dark_mode | None = None
        self._last_tick_signature: tuple | None = None
        self._last_conn_markup: str | None = None

    # --- Build ------------------------------------------------------------------

    def build(self) -> None:
        theme.apply_head()
        self._dark = ui.dark_mode()  # drives Quasar (menus, inputs, selects) theming
        with ui.element("div").classes("gm-root"):
            self._build_topbar()
            with ui.element("div").classes("gm-content"):
                self._build_main()
                self._build_bottom()
        # Input diffing runs from the UI timer. The macOS backend itself owns a
        # GameController helper process so GCController never runs on this timer.
        ui.timer(1.0 / config.POLL_RATE_HZ, self._poll_input)
        ui.timer(1.0 / config.UI_REFRESH_HZ, self._tick)
        ui.timer(0.1, lambda: self.set_theme(self._theme_mode), once=True)
        self.select_control(control_ids.CONTROL_IDS[4])  # open A Button by default

    def _build_topbar(self) -> None:
        with ui.element("div").classes("gm-topbar").style(
            "display:flex; align-items:center; gap:16px; padding:0 20px"
        ):
            ui.html(f'<div class="gm-appicon"><img src="/assets/{config.ICON_ASSET}" alt="Gamepad"></div>')
            self._last_conn_markup = self._conn_markup(ConnectionState())
            self._conn_pill = ui.html(self._last_conn_markup)
            ui.element("div").style("width:1px; height:34px; background:var(--border)")
            ui.label("MIDI Device").classes("gm-label")
            self._output_status = ui.html(self._output_markup())
            ui.element("div").style("flex-grow:1")
            ui.label("MIDI Map Mode").classes("gm-label")
            self._map_toggle = ui.switch(value=False, on_change=lambda e: self.set_map_mode(e.value)).props(
                'color=purple-14'
            ).classes("gm-map-toggle")
            ui.label("Profile").classes("gm-label")
            ui.select(
                repository.list_profiles(), value=self._profile.name,
                on_change=lambda e: self.set_profile(e.value),
            ).props("outlined dense options-dense").style("min-width:150px")
            self._build_menu()

    def _build_menu(self) -> None:
        with ui.button(icon="menu").props("flat round color=grey-8"):
            with ui.menu():
                ui.menu_item("New profile", self._new_profile)
                ui.menu_item("Duplicate profile", self._duplicate_profile)
                ui.menu_item("Reset to defaults", self._reset_profile)
                ui.menu_item("Delete profile", self._delete_profile)
                ui.separator()
                for value, label in config.THEME_OPTIONS:
                    ui.menu_item(f"Theme: {label}", lambda v=value: self.set_theme(v))
                ui.separator()
                ui.menu_item("Retry controller", self._adapter.reconnect)

    def _build_main(self) -> None:
        with ui.element("div").classes("gm-main"):
            with ui.element("div").classes("gm-card gm-col").style("padding:16px"):
                ui.html('<div class="gm-card-title">Controls</div>')
                with ui.element("div").classes("gm-scroll"):
                    self._controls.build()
            with ui.element("div").classes("gm-center"):
                self._live.build()
                with ui.element("div").classes("gm-twin-wrap"):
                    self._twin.build(
                        config.LIGHT_THEME["controller_image"],
                        config.DARK_THEME["controller_image"],
                    )
            with ui.element("div").classes("gm-card gm-col").style("padding:16px"):
                ui.html('<div class="gm-card-title">Mapping</div>')
                with ui.element("div").classes("gm-scroll"):
                    self._mapping.build()

    def _build_bottom(self) -> None:
        with ui.element("div").classes("gm-bottom"):
            self._activity.build()
            self._sysinfo.build()

    # --- Timer tick -------------------------------------------------------------

    def _poll_input(self) -> None:
        self._adapter.tick()

    def _tick(self) -> bool:
        events = self._store.drain()
        if self._learning:
            self._maybe_learn(events)
        connection = self._store.connection()
        signature = self._render_signature(connection)
        if not events and signature == self._last_tick_signature:
            return False
        connected = connection.connected
        changed = False
        changed = self._twin.refresh(connected) or changed
        changed = self._controls.refresh() or changed
        changed = self._live.refresh() or changed
        changed = self._activity.refresh() or changed
        changed = self._sysinfo.refresh() or changed
        if self._conn_pill is not None:
            markup = self._conn_markup(connection)
            if markup != self._last_conn_markup:
                self._conn_pill.set_content(markup)
                self._last_conn_markup = markup
                changed = True
        self._last_tick_signature = signature
        return changed

    # --- Actions ----------------------------------------------------------------

    def select_control(self, control_id: str) -> None:
        self._selected = control_id
        self._mapping.show(control_id)
        self._controls.scroll_to(control_id)

    def set_map_mode(self, enabled: bool) -> None:
        self._map_mode = bool(enabled)

    def on_mapping_changed(self, mapping: MidiMapping) -> None:
        mapping = normalize_mapping(mapping)
        self._profile.mappings[mapping.control_id] = mapping
        self._engine.update_mapping(mapping)
        self._autosave()

    def reset_mapping(self, control_id: str) -> None:
        mapping = default_mapping(control_id)
        self._profile.mappings[control_id] = mapping
        self._engine.update_mapping(mapping)
        self._autosave()
        self._mapping.show(control_id)

    def toggle_disable_mapping(self, control_id: str) -> None:
        mapping = self._profile.mappings[control_id]
        mapping.enabled = not mapping.enabled
        self._engine.update_mapping(mapping)
        self._autosave()
        ui.notify(f"{control_ids.get_control(control_id).label} "
                  f"{'enabled' if mapping.enabled else 'disabled'}")
        self._mapping.show(control_id)

    def start_learn(self) -> None:
        self._learning = True
        ui.notify("Learn: press a control on the gamepad…", color="purple")

    def _maybe_learn(self, events: list[ControllerEvent]) -> None:
        for event in events:
            if event.event_type == "button" and event.pressed:
                self._learning = False
                self.select_control(event.control_id)
                ui.notify(f"Learned {control_ids.get_control(event.control_id).label}")
                return

    def _output_markup(self) -> str:
        """Status pill for the app's own virtual MIDI device."""
        output_name = self._engine.output_name
        active = output_name is not None
        dot = "gm-dot-green" if active else "gm-dot-red"
        label = output_name or config.virtual_port_name(self._store.connection().controller_name)
        return (f'<div class="gm-pill"><span class="gm-dot {dot}"></span>'
                f'{label}</div>')

    def set_profile(self, name: str) -> None:
        self._profile = repository.load_profile(name)
        self._engine.set_profile(self._profile)
        self._mapping._get_mapping = self._profile.get
        self._persist_setting("active_profile", name)
        if self._selected:
            self._mapping.show(self._selected)
        ui.notify(f"Loaded profile '{name}'")

    def set_theme(self, mode: str) -> None:
        self._theme_mode = mode
        self._persist_setting("theme", mode)
        theme.set_theme(mode)  # sets data-theme for our CSS variables + artwork swap
        if self._dark is not None:  # sync Quasar components (menus, inputs, selects)
            if mode == "dark":
                self._dark.enable()
            elif mode == "light":
                self._dark.disable()
            else:
                self._dark.set_value(None)  # auto: follow system

    # --- Profile menu actions ---------------------------------------------------

    def _new_profile(self) -> None:
        self._name_dialog("New profile", "New Profile", self._create_profile)

    def _create_profile(self, name: str) -> None:
        profile = default_profile(name)
        repository.save_profile(profile)
        self.set_profile(name)
        self._rebuild_topbar()

    def _duplicate_profile(self) -> None:
        def do(name: str) -> None:
            clone = Profile(name=name, midi_output=self._profile.midi_output,
                            mappings={k: MidiMapping.from_dict(k, v.to_dict())
                                      for k, v in self._profile.mappings.items()})
            repository.save_profile(clone)
            self.set_profile(name)
            self._rebuild_topbar()

        self._name_dialog("Duplicate profile", f"{self._profile.name} Copy", do)

    def _reset_profile(self) -> None:
        self._profile = default_profile(self._profile.name)
        repository.save_profile(self._profile)
        self._engine.set_profile(self._profile)
        self._mapping._get_mapping = self._profile.get
        if self._selected:
            self._mapping.show(self._selected)
        ui.notify("Profile reset to defaults")

    def _delete_profile(self) -> None:
        if self._profile.name == "Default":
            ui.notify("Cannot delete the Default profile", color="warning")
            return
        repository.delete_profile(self._profile.name)
        self.set_profile("Default")
        self._rebuild_topbar()

    def _name_dialog(self, title: str, default: str, on_ok) -> None:
        with ui.dialog() as dialog, ui.card():
            ui.label(title).classes("text-lg font-bold")
            name_input = ui.input(value=default).props("outlined dense").classes("w-64")
            with ui.row():
                ui.button("Cancel", on_click=dialog.close).props("flat")
                ui.button("OK", on_click=lambda: (dialog.close(), on_ok(name_input.value)))
        dialog.open()

    # --- Helpers ----------------------------------------------------------------

    def _autosave(self) -> None:
        try:
            repository.save_profile(self._profile)
        except OSError as exc:
            logger.warning("profile autosave failed: %s", exc)

    def _persist_setting(self, key: str, value) -> None:
        from app import settings_store

        try:
            self._settings = settings_store.update_setting(key, value)
        except OSError as exc:
            logger.warning("settings save failed: %s", exc)

    def _resolved_theme(self) -> str:
        return "dark" if self._theme_mode == "dark" else "light"

    def _render_signature(self, connection: ConnectionState) -> tuple:
        return (
            connection.connected,
            connection.controller_name,
            connection.battery_level,
            self._selected,
            self._map_mode,
            self._learning,
            self._store.version(),
            self._store.is_live(),
            tuple(self._store.activity_series()),
        )

    def _rebuild_topbar(self) -> None:
        ui.navigate.reload()  # simplest reliable refresh of profile dropdown

    @staticmethod
    def _conn_markup(state: ConnectionState) -> str:
        if state.connected:
            return ('<div class="gm-pill"><span class="gm-dot gm-dot-green"></span>'
                    f'{state.controller_name or "Connected"}</div>')
        return ('<div class="gm-pill"><span class="gm-dot gm-dot-red"></span>No Controller</div>')
