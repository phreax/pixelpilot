"""Controller layer: stable control IDs, normalized events, and the adapter.

The UI and MIDI engine depend only on stable ``control_id`` strings and normalized
:class:`~app.controller.events.ControllerEvent` values — never on raw platform
button indices or axis IDs.
"""
