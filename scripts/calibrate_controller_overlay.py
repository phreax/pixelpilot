"""Calibrate controller overlay geometry against artwork assets.

This script is intentionally outside the app runtime. It measures likely circular
control centers in an artwork image, writes a visual review image with all overlays,
and prints coordinate override candidates in the 1000x1000 viewBox used by the UI.

Usage:
    python scripts/calibrate_controller_overlay.py assets/gamepad-stylized-dark.png \
        --theme dark --out /tmp/gamepad-dark-calibration.png

The automatic circle detection is a starting point, not an authority: review the output
image before copying any generated coordinates into ``app/ui/coordinates.py``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from app.ui.coordinates import DARK_GEOMS, GEOMS, Geom

VIEWBOX = 1000
AUTO_CIRCLE_CONTROLS = {
    "button_a",
    "button_b",
    "button_x",
    "button_y",
    "button_minus",
    "button_home",
    "button_plus",
    "button_utility_1",
    "button_utility_2",
}


def main() -> None:
    args = _parse_args()
    geoms = DARK_GEOMS if args.theme == "dark" else GEOMS
    image = Image.open(args.image).convert("RGBA")
    measured = _measure_circles(args.image, geoms)
    review = _draw_review(image, geoms, measured)
    review.save(args.out)
    print(f"review image: {args.out}")
    print("candidate overrides:")
    for cid, (x, y, radius) in measured.items():
        print(f'    "{cid}": ({x:.1f}, {y:.1f}, {radius:.1f}),')


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--theme", choices=("light", "dark"), default="dark")
    parser.add_argument("--out", type=Path, default=Path("/tmp/gamepad-overlay-calibration.png"))
    return parser.parse_args()


def _measure_circles(path: Path, geoms: tuple[Geom, ...]) -> dict[str, tuple[float, float, float]]:
    image = cv2.imread(str(path))
    if image is None:
        raise SystemExit(f"Could not read image: {path}")
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    result: dict[str, tuple[float, float, float]] = {}
    for geom in geoms:
        if geom.control_id not in AUTO_CIRCLE_CONTROLS:
            continue
        candidate = _best_circle(gray, geom, w, h)
        if candidate is not None:
            result[geom.control_id] = candidate
    return result


def _best_circle(gray: np.ndarray, geom: Geom, width: int, height: int) -> tuple[float, float, float] | None:
    expected_x = int(geom.cx / VIEWBOX * width)
    expected_y = int(geom.cy / VIEWBOX * height)
    search = int(max(geom.r * 3.0, 70) / VIEWBOX * width)
    x0, x1 = max(0, expected_x - search), min(width, expected_x + search)
    y0, y1 = max(0, expected_y - search), min(height, expected_y + search)
    crop = cv2.medianBlur(gray[y0:y1, x0:x1], 5)
    circles = cv2.HoughCircles(
        crop,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=max(20, int(geom.r * 0.8 / VIEWBOX * width)),
        param1=80,
        param2=18,
        minRadius=max(5, int(geom.r * 0.55 / VIEWBOX * width)),
        maxRadius=max(8, int(geom.r * 1.8 / VIEWBOX * width)),
    )
    if circles is None:
        return None
    candidates = np.round(circles[0]).astype(int)
    best = min(
        candidates,
        key=lambda c: (c[0] + x0 - expected_x) ** 2 + (c[1] + y0 - expected_y) ** 2,
    )
    cx = (best[0] + x0) / width * VIEWBOX
    cy = (best[1] + y0) / height * VIEWBOX
    radius = best[2] / width * VIEWBOX
    return cx, cy, radius


def _draw_review(
    image: Image.Image,
    geoms: tuple[Geom, ...],
    measured: dict[str, tuple[float, float, float]],
) -> Image.Image:
    scale = image.width / VIEWBOX
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for geom in geoms:
        x, y, radius = measured.get(geom.control_id, (geom.cx, geom.cy, geom.r))
        x *= scale
        y *= scale
        radius *= scale
        if geom.shape == "circle":
            draw.ellipse(
                [x - radius, y - radius, x + radius, y + radius],
                fill=(124, 77, 255, 90),
                outline=(124, 77, 255, 255),
                width=5,
            )
        elif geom.shape == "dpad":
            draw.ellipse(
                [x - radius, y - radius, x + radius, y + radius],
                fill=(240, 59, 211, 70),
                outline=(240, 59, 211, 230),
                width=4,
            )
    return Image.alpha_composite(image, overlay)


if __name__ == "__main__":
    main()
