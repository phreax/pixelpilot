"""Controller digital twin: artwork + live SVG overlay (PRD §11).

Both theme artworks are rendered and CSS shows the one matching ``data-theme`` (so
'system' works with no round-trip). A fixed-viewBox SVG on top draws semitransparent
state fills: magenta for live input, purple for the selected control. D-pad directions
are triangles matching the pad; sticks show a selection ring plus a magenta direction
arrow. Invisible hit-region divs handle click-to-select in Map Mode. The overlay is
redrawn on a UI timer draining the state store — never via full-page rerenders.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from nicegui import ui

from app.config import DEFAULT_DEADZONE
from app.controller import control_ids
from app.state.store import StateStore
from app.ui import coordinates
from app.ui.coordinates import GEOMS, STICK_ANCHORS, Geom

VIEWBOX = 1000

_MAGENTA_FILL = "rgba(240, 59, 211, 0.55)"
_MAGENTA_LINE = "var(--magenta-500)"
_PURPLE_FILL = "rgba(124, 77, 255, 0.48)"
_PURPLE_LINE = "var(--purple-500)"
_GLOW = "filter:drop-shadow(0 0 8px rgba(124,77,255,.7))"

# Triangular clip-paths for the d-pad hover/hit regions, per direction.
_DPAD_CLIP = {
    "up": "polygon(50% 0%, 100% 100%, 0% 100%)",
    "down": "polygon(0% 0%, 100% 0%, 50% 100%)",
    "left": "polygon(0% 50%, 100% 0%, 100% 100%)",
    "right": "polygon(100% 50%, 0% 0%, 0% 100%)",
}


class ControllerTwin:
    def __init__(
        self,
        store: StateStore,
        *,
        on_select: Callable[[str], None],
        get_selected: Callable[[], str | None],
        get_map_mode: Callable[[], bool],
    ) -> None:
        self._store = store
        self._on_select = on_select
        self._get_selected = get_selected
        self._get_map_mode = get_map_mode
        self._stage: ui.element | None = None
        self._overlay: ui.html | None = None

    def build(self, light_image: str, dark_image: str) -> None:
        with ui.element("div").classes("gm-stage") as stage:
            self._stage = stage
            ui.html(
                f'<img class="gm-base gm-base-light" src="/assets/{light_image}" alt="Controller">'
                f'<img class="gm-base gm-base-dark" src="/assets/{dark_image}" alt="Controller">'
            )
            self._overlay = ui.html("").classes("gm-overlay")
            self._build_hit_regions()

    def set_image(self, *_a, **_k) -> None:
        """No-op: both artworks are present and swapped by CSS via data-theme."""

    # --- Hit regions (click-to-select in Map Mode) ------------------------------

    def _build_hit_regions(self) -> None:
        pct = 100 / VIEWBOX
        for geom in GEOMS:
            if geom.shape == "stick":
                continue  # the press-region circle covers the stick
            size = 2 * geom.r * pct
            # D-pad hit areas are triangular (matching the highlight); others round.
            if geom.shape == "dpad":
                clip = _DPAD_CLIP[geom.control_id.rsplit("_", 1)[1]]
                shape_css = f"clip-path:{clip}; border-radius:0;"
                size *= 1.25  # triangles need a slightly larger box to cover the arm
            else:
                shape_css = "border-radius:50%;"
            hit = (
                ui.element("div")
                .style(
                    f"position:absolute; left:{geom.cx * pct}%; top:{geom.cy * pct}%;"
                    f"width:{size}%; height:{size}%; transform:translate(-50%,-50%);"
                    f"{shape_css} cursor:pointer;"
                )
                .classes("gm-hit")
            )
            hit.on("click", lambda _e, cid=geom.control_id: self._on_select(cid))

    # --- Live overlay -----------------------------------------------------------

    def refresh(self, connected: bool) -> None:
        if self._overlay is None or self._stage is None:
            return
        stage_classes = ["gm-stage"]
        if not connected:
            stage_classes.append("disconnected")
        if self._get_map_mode():
            stage_classes.append("map-mode")
        self._stage._classes = stage_classes
        self._stage.update()

        selected = self._get_selected()
        parts: list[str] = []

        for geom in GEOMS:
            cid = geom.control_id
            is_sel = cid == selected
            if geom.shape == "trigger":
                parts.append(_trigger(geom, self._store.value(cid)))
            elif geom.shape == "dpad":
                fill, line = _colors(self._store.is_pressed(cid), is_sel)
                if fill:
                    parts.append(_dpad_triangle(geom, cid.rsplit("_", 1)[1], fill, line, is_sel))
            elif geom.shape == "circle":
                pressed = self._store.is_pressed(cid)
                fill, line = _colors(pressed, is_sel)
                if fill:
                    parts.append(_circle(geom, fill, line, is_sel))
            elif geom.shape == "stick" and is_sel:
                parts.append(_circle(geom, _PURPLE_FILL, _PURPLE_LINE, True))
                parts.append(_axis_arrow(geom, "x" if cid.endswith("_x") else "y"))

        # Stick direction arrows on top (magenta triangle in the input direction).
        for stick, anchor in STICK_ANCHORS.items():
            x, y = self._store.stick_vector(stick)
            parts.append(_arrow(anchor, x, y))

        self._overlay.set_content(
            f'<svg viewBox="0 0 {VIEWBOX} {VIEWBOX}" xmlns="http://www.w3.org/2000/svg">'
            f'{"".join(p for p in parts if p)}</svg>'
        )


def _colors(pressed: bool, selected: bool) -> tuple[str | None, str | None]:
    """Return (fill, stroke) for a control's overlay, or (None, None) when idle."""
    if pressed and selected:
        return _MAGENTA_FILL, _PURPLE_LINE
    if pressed:
        return _MAGENTA_FILL, _MAGENTA_LINE
    if selected:
        return _PURPLE_FILL, _PURPLE_LINE
    return None, None


def _circle(g: Geom, fill: str, line: str, glow: bool) -> str:
    style = f' style="{_GLOW}"' if glow else ""
    return (
        f'<circle cx="{g.cx}" cy="{g.cy}" r="{g.r}" fill="{fill}" '
        f'stroke="{line}" stroke-width="4"{style}/>'
    )


def _dpad_triangle(g: Geom, direction: str, fill: str, line: str, glow: bool) -> str:
    s, cx, cy = g.r, g.cx, g.cy
    a, b = s * 0.9, s * 0.75
    if direction == "up":
        pts = [(cx, cy - s), (cx - a, cy + b), (cx + a, cy + b)]
    elif direction == "down":
        pts = [(cx, cy + s), (cx - a, cy - b), (cx + a, cy - b)]
    elif direction == "left":
        pts = [(cx - s, cy), (cx + b, cy - a), (cx + b, cy + a)]
    else:  # right
        pts = [(cx + s, cy), (cx - b, cy - a), (cx - b, cy + a)]
    points = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    style = f' style="{_GLOW}"' if glow else ""
    return (
        f'<polygon points="{points}" fill="{fill}" stroke="{line}" '
        f'stroke-width="3" stroke-linejoin="round"{style}/>'
    )


def _arrow(anchor: Geom, x: float, y: float) -> str:
    magnitude = min(1.0, math.hypot(x, y))
    if magnitude < DEFAULT_DEADZONE:
        return ""
    angle = math.degrees(math.atan2(-y, x))  # +y up -> SVG y down
    offset = magnitude * anchor.r * 0.5
    cx = anchor.cx + math.cos(math.radians(angle)) * offset
    cy = anchor.cy + math.sin(math.radians(angle)) * offset
    s = anchor.r * 0.52
    points = f"{cx + s},{cy} {cx - s * 0.55},{cy - s * 0.95} {cx - s * 0.55},{cy + s * 0.95}"
    return (
        f'<polygon points="{points}" fill="{_MAGENTA_LINE}" '
        f'transform="rotate({angle:.1f} {cx} {cy})" opacity="{0.6 + 0.4 * magnitude:.2f}"/>'
    )


def _axis_arrow(g: Geom, axis: str) -> str:
    """A purple double-headed arrow along the selected stick axis (x or y)."""
    cx, cy, r = g.cx, g.cy, g.r * 0.72
    h = 15  # arrowhead size
    if axis == "x":
        x1, x2 = cx - r, cx + r
        line = f'<line x1="{x1}" y1="{cy}" x2="{x2}" y2="{cy}"'
        heads = (
            f'<polygon points="{x2},{cy} {x2 - h},{cy - h * 0.6} {x2 - h},{cy + h * 0.6}"/>'
            f'<polygon points="{x1},{cy} {x1 + h},{cy - h * 0.6} {x1 + h},{cy + h * 0.6}"/>'
        )
    else:
        y1, y2 = cy - r, cy + r
        line = f'<line x1="{cx}" y1="{y1}" x2="{cx}" y2="{y2}"'
        heads = (
            f'<polygon points="{cx},{y2} {cx - h * 0.6},{y2 - h} {cx + h * 0.6},{y2 - h}"/>'
            f'<polygon points="{cx},{y1} {cx - h * 0.6},{y1 + h} {cx + h * 0.6},{y1 + h}"/>'
        )
    return (
        f'<g fill="{_PURPLE_LINE}" style="{_GLOW}">'
        f'{line} stroke="{_PURPLE_LINE}" stroke-width="6" stroke-linecap="round"/>'
        f'{heads}</g>'
    )


def _trigger(g: Geom, value: float) -> str:
    value = max(0.0, min(1.0, value))
    if value <= 0.02:
        return ""
    height = value * (g.r * 1.6)
    top = g.cy + (g.r * 0.8) - height
    return (
        f'<rect x="{g.cx - g.r * 0.35}" y="{top:.1f}" width="{g.r * 0.7}" '
        f'height="{height:.1f}" rx="{g.r * 0.2}" fill="{_MAGENTA_FILL}" '
        f'stroke="{_MAGENTA_LINE}" stroke-width="2"/>'
    )
