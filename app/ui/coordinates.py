"""Controller twin overlay geometry (PRD §11).

Coordinates are in a fixed ``0 0 1000 1000`` viewBox matching the square controller
artwork, so the SVG overlay lines up with the image at any rendered size. The lavender
controls (sticks, d-pad, face buttons, home) were measured directly from
``assets/gamepad-stylized-light.png`` by detecting their blobs; the light-colored
buttons (minus/plus/utility/shoulders/triggers) are placed relative to those.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Geom:
    control_id: str
    shape: str          # "circle" | "stick" | "trigger"
    cx: float
    cy: float
    r: float = 32.0     # circle/stick radius; trigger uses it as half-width


# Measured centers (blob centroids) in the 1000-viewBox.
GEOMS: tuple[Geom, ...] = (
    # Sticks (press shares the stick center; the twin draws a ring for press).
    Geom("left_stick_x", "stick", 230, 299, 52),
    Geom("left_stick_y", "stick", 230, 299, 52),
    Geom("left_stick_press", "circle", 230, 299, 52),
    Geom("right_stick_x", "stick", 628, 451, 52),
    Geom("right_stick_y", "stick", 628, 451, 52),
    Geom("right_stick_press", "circle", 628, 451, 52),
    # Face buttons (measured).
    Geom("button_x", "circle", 761, 250, 33),
    Geom("button_y", "circle", 697, 315, 33),
    Geom("button_a", "circle", 825, 316, 33),
    Geom("button_b", "circle", 762, 383, 33),
    # D-pad (cross centroid 368,464; arms offset ~47 from center). Drawn as triangles.
    Geom("dpad_up", "dpad", 368, 417, 30),
    Geom("dpad_down", "dpad", 368, 511, 30),
    Geom("dpad_left", "dpad", 321, 464, 30),
    Geom("dpad_right", "dpad", 415, 464, 30),
    # System row (measured off a coordinate grid over the artwork).
    Geom("button_minus", "circle", 374, 230, 21),
    Geom("button_home", "circle", 497, 229, 26),
    Geom("button_plus", "circle", 615, 231, 21),
    Geom("button_utility_1", "circle", 432, 300, 19),
    Geom("button_utility_2", "circle", 556, 300, 19),
    # Shoulders + triggers hug the top corners of the pad (not visible head-on,
    # so shown as compact indicators rather than floating in empty space).
    Geom("left_shoulder", "circle", 235, 178, 34),
    Geom("right_shoulder", "circle", 762, 178, 34),
    Geom("left_trigger", "trigger", 250, 128, 28),
    Geom("right_trigger", "trigger", 748, 128, 28),
)

GEOMS_BY_ID: dict[str, Geom] = {g.control_id: g for g in GEOMS}

# The single geom used to draw each stick's direction triangle.
STICK_ANCHORS = {
    "left_stick": GEOMS_BY_ID["left_stick_press"],
    "right_stick": GEOMS_BY_ID["right_stick_press"],
}
