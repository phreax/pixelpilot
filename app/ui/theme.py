"""Design system: color tokens, typography, and global CSS (PRD §6, §7, §26).

The whole look is driven by CSS custom properties sourced from ``app.config`` so there
is one source of truth for color. Light/dark are switched by a ``data-theme`` attribute
on ``<html>``; the controller artwork swaps but its colors never change.

Aesthetic: refined, flat, spacious macOS-native creative tool. Native SF Pro type,
soft shadows, generous radius, purple = configure/select, magenta = live input.
"""

from __future__ import annotations

from nicegui import ui

from app import config

FONT_STACK = (
    '-apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", '
    '"Helvetica Neue", "Segoe UI", sans-serif'
)


def _vars(theme: dict) -> str:
    c = config.COLORS
    return f"""
      --purple-600: {c['purple_600']};
      --purple-500: {c['purple_500']};
      --purple-100: {c['purple_100']};
      --magenta-500: {c['magenta_500']};
      --magenta-400: {c['magenta_400']};
      --magenta-overlay: {c['magenta_overlay']};
      --green: {c['green']};
      --amber: {c['amber']};
      --red: {c['red']};
      --app-bg: {theme['app_bg']};
      --top-bar: {theme['top_bar']};
      --card-bg: {theme['card_bg']};
      --surface: {theme['surface']};
      --text: {theme['text']};
      --text-secondary: {theme['text_secondary']};
      --border: {theme['border']};
      --disabled: {theme['disabled']};
      --shadow: {theme['shadow']};
    """


def global_css() -> str:
    """Return the full stylesheet (light default + dark override + components)."""
    return f"""
    <style>
      :root {{ {_vars(config.LIGHT_THEME)} }}
      :root[data-theme="dark"] {{ {_vars(config.DARK_THEME)} }}

      html, body {{
        font-family: {FONT_STACK};
        background: var(--app-bg);
        color: var(--text);
        margin: 0; height: 100%;
        -webkit-font-smoothing: antialiased;
      }}
      /* Make NiceGUI's page containers fill the window so the app never scrolls. */
      #app, .q-layout, .q-page-container, .q-page, .nicegui-content {{
        height: 100vh; min-height: 100vh; width: 100%; max-width: none;
        padding: 0; margin: 0; overflow: hidden;
      }}
      .nicegui-content {{ align-items: stretch; }}
      * {{ transition: background-color .18s ease, border-color .18s ease, color .18s ease; }}

      /* --- App layout (fills viewport in both dimensions, no page scroll) --- */
      .gm-root {{ display: flex; flex-direction: column; height: 100vh; width: 100%;
        overflow: hidden; }}
      .gm-content {{ flex: 1; min-height: 0; width: 100%; display: flex;
        flex-direction: column; gap: 16px; padding: 16px 20px; box-sizing: border-box; }}
      .gm-main {{ flex: 1; min-height: 0; width: 100%; display: grid;
        grid-template-columns: minmax(220px, 300px) minmax(0, 1fr) minmax(300px, 360px);
        gap: 16px; }}
      .gm-bottom {{ flex: 0 0 auto; width: 100%; display: grid;
        grid-template-columns: 1.5fr 1fr; gap: 16px; }}
      .gm-col {{ min-height: 0; display: flex; flex-direction: column; }}
      .gm-scroll {{ flex: 1; min-height: 0; overflow-y: auto; }}
      .gm-center {{ min-height: 0; display: flex; flex-direction: column;
        align-items: center; gap: 12px; }}

      /* --- Cards --- */
      .gm-card {{
        background: var(--card-bg);
        border: 1px solid var(--border);
        border-radius: 18px;
        box-shadow: var(--shadow);
      }}
      .gm-card-title {{
        font-size: 14px; font-weight: 700; letter-spacing: .2px;
        color: var(--text); margin-bottom: 10px;
      }}

      /* --- Top bar --- */
      .gm-topbar {{
        flex: 0 0 auto;
        background: var(--top-bar);
        border-bottom: 1px solid var(--border);
        height: 62px;
      }}
      .gm-appicon {{
        width: 42px; height: 42px; border-radius: 12px;
        display: flex; align-items: center; justify-content: center;
      }}
      .gm-appicon img {{ width: 42px; height: 42px; object-fit: contain; }}
      .gm-pill {{
        display: inline-flex; align-items: center; gap: 9px;
        background: var(--surface); border: 1px solid var(--border);
        border-radius: 999px; padding: 9px 16px; font-weight: 600; font-size: 14px;
      }}
      .gm-dot {{ width: 9px; height: 9px; border-radius: 50%; }}
      .gm-dot-green {{ background: var(--green); box-shadow: 0 0 0 4px rgba(39,198,104,.16); }}
      .gm-dot-red {{ background: var(--red); box-shadow: 0 0 0 4px rgba(230,84,84,.14); }}
      .gm-dot-magenta {{ background: var(--magenta-500); }}
      .gm-label {{ color: var(--text-secondary); font-weight: 600; font-size: 14px; }}

      /* --- Controls list --- */
      .gm-control-row {{
        display: flex; align-items: center; gap: 12px;
        padding: 11px 12px; border-radius: 13px; cursor: pointer;
        border: 1px solid transparent;
      }}
      .gm-control-row:hover {{ background: var(--surface); }}
      .gm-control-row.selected {{
        background: var(--purple-100); border-color: rgba(124,77,255,.28);
      }}
      :root[data-theme="dark"] .gm-control-row.selected {{
        background: rgba(124,77,255,.16); border-color: rgba(124,77,255,.4);
      }}
      .gm-control-row.flash {{ background: var(--magenta-overlay); }}
      .gm-badge {{
        width: 32px; height: 32px; border-radius: 50%; flex: 0 0 auto;
        display: flex; align-items: center; justify-content: center;
        background: var(--surface); border: 1px solid var(--border);
        font-size: 12px; font-weight: 700; color: var(--text-secondary);
      }}
      .gm-control-name {{ font-size: 14px; font-weight: 600; line-height: 1.15; }}
      .gm-control-sub {{ font-size: 12px; color: var(--text-secondary); }}

      /* --- Twin --- */
      /* The wrap is a size container; the stage is an EXACT square = min(w,h) so the
         image, SVG overlay, and hit regions all share one identical box (alignment). */
      .gm-twin-wrap {{ flex: 1; min-height: 0; width: 100%; container-type: size;
        display: flex; align-items: center; justify-content: center; }}
      .gm-stage {{ position: relative;
        width: min(100cqw, 100cqh); height: min(100cqw, 100cqh);
        --gm-overlay-y: 0%;
        --gm-overlay-scale: 1;
      }}
      .gm-stage img.gm-base {{ position: absolute; inset: 0; width: 100%; height: 100%;
        object-fit: contain; -webkit-user-drag: none; user-select: none;
        z-index: 0;
        transition: opacity .2s ease, filter .2s ease;
        /* Soft edges so the artwork's backdrop blends into the app background. */
        -webkit-mask-image:
          linear-gradient(to bottom, transparent 0%, #000 7%, #000 90%, transparent 100%),
          linear-gradient(to right, transparent 0%, #000 6%, #000 94%, transparent 100%),
          radial-gradient(ellipse 78% 74% at 50% 43%, #000 62%, transparent 100%);
        -webkit-mask-composite: source-in, source-in;
        mask-image:
          linear-gradient(to bottom, transparent 0%, #000 7%, #000 90%, transparent 100%),
          linear-gradient(to right, transparent 0%, #000 6%, #000 94%, transparent 100%),
          radial-gradient(ellipse 78% 74% at 50% 43%, #000 62%, transparent 100%);
        mask-composite: intersect; }}
      .gm-base-dark {{ display: none; }}
      :root[data-theme="dark"] .gm-base-light {{ display: none; }}
      :root[data-theme="dark"] .gm-base-dark {{
        display: block;
        transform: translateY(-2.2%) scale(.988);
        opacity: .96;
        filter: saturate(.96) contrast(.98);
      }}
      :root[data-theme="dark"] .gm-stage {{
        --gm-overlay-y: -2.2%;
        --gm-overlay-scale: .988;
      }}
      :root[data-theme="dark"] .gm-stage::after {{
        content: ""; position: absolute; inset: 0; pointer-events: none;
        z-index: 1;
        background:
          radial-gradient(ellipse 78% 72% at 50% 43%,
            transparent 58%,
            rgba(17,18,24,.32) 78%,
            var(--app-bg) 100%);
      }}
      .gm-stage.disconnected img.gm-base {{ opacity: .35; filter: grayscale(.4); }}
      .gm-overlay, .gm-hit-layer {{
        position: absolute; inset: 0;
        transform: translateY(var(--gm-overlay-y)) scale(var(--gm-overlay-scale));
        transform-origin: 50% 50%;
      }}
      .gm-overlay {{ pointer-events: none; z-index: 2; }}
      .gm-overlay svg {{ width: 100%; height: 100%; }}
      .gm-svg-dark {{ display: none; }}
      :root[data-theme="dark"] .gm-svg-light {{ display: none; }}
      :root[data-theme="dark"] .gm-svg-dark {{ display: block; }}
      .gm-hit-layer {{ z-index: 3; pointer-events: none; }}
      .gm-hit-layer-dark {{ display: none; }}
      :root[data-theme="dark"] .gm-hit-layer-light {{ display: none; }}
      :root[data-theme="dark"] .gm-hit-layer-dark {{ display: block; }}
      .gm-hit {{ position: absolute; pointer-events: none; z-index: 3; }}
      .gm-stage.map-mode .gm-hit {{ pointer-events: auto; }}
      .gm-stage.map-mode .gm-hit {{ border: 0; }}
      .gm-stage.map-mode .gm-hit:hover {{ background: rgba(124,77,255,.22);
        filter: drop-shadow(0 0 8px rgba(124,77,255,.45)); }}

      /* Force Quasar's switch internals to the app's purple, including dark mode. */
      .gm-map-toggle .q-toggle__inner--truthy,
      .gm-map-toggle .q-toggle__inner--truthy .q-toggle__track,
      .gm-map-toggle .q-toggle__inner--truthy .q-toggle__thumb {{
        color: var(--purple-500) !important;
      }}
      .gm-map-toggle .q-toggle__inner--truthy .q-toggle__track {{
        opacity: .34;
      }}
      .gm-map-toggle .q-toggle__inner--truthy .q-toggle__thumb::after {{
        background: var(--purple-500) !important;
      }}

      /* --- Segmented / buttons / steppers --- */
      .gm-seg {{ display: flex; background: var(--surface); border: 1px solid var(--border);
        border-radius: 12px; padding: 4px; gap: 4px; }}
      .gm-seg button {{ flex: 1; border: 0; background: transparent; color: var(--text-secondary);
        font-weight: 700; font-size: 14px; padding: 8px 0; border-radius: 9px; cursor: pointer; }}
      .gm-seg button.active {{ background: var(--purple-600); color: #fff;
        box-shadow: 0 4px 12px rgba(109,53,232,.3); }}
      .gm-primary {{ background: var(--purple-600); color: #fff; font-weight: 700;
        border: 0; border-radius: 13px; padding: 12px 18px; cursor: pointer; width: 100%;
        box-shadow: 0 6px 16px rgba(109,53,232,.28); }}
      .gm-primary:hover {{ background: var(--purple-500); }}
      .gm-iconbtn {{ background: var(--surface); border: 1px solid var(--border);
        border-radius: 13px; padding: 12px; cursor: pointer; color: var(--red); }}

      /* --- Live input pill + activity --- */
      .gm-live {{ display: inline-flex; align-items: center; gap: 12px;
        background: var(--card-bg); border: 1px solid var(--border); box-shadow: var(--shadow);
        border-radius: 999px; padding: 10px 20px; font-weight: 600; }}
      .gm-live-bars {{ display: flex; gap: 4px; align-items: center; }}
      .gm-live-bars span {{ width: 5px; height: 15px; border-radius: 3px; background: var(--border); }}
      .gm-live-bars span.on {{ background: var(--magenta-500); }}
      .gm-monitor-head {{ display: flex; align-items: center; justify-content: space-between;
        gap: 12px; margin-bottom: 10px; }}
      .gm-monitor-tabs {{ display: inline-flex; gap: 3px; padding: 3px; border-radius: 999px;
        background: var(--surface); border: 1px solid var(--border); flex-shrink: 0; }}
      .gm-monitor-tab {{ border: 0; border-radius: 999px; padding: 6px 10px;
        background: transparent; color: var(--text-secondary); font-weight: 800;
        font-size: 11px; cursor: pointer; letter-spacing: 0; }}
      .gm-monitor-tab.active {{ background: var(--purple-600); color: white; }}
      .gm-monitor-body {{ min-height: 78px; }}
      .gm-activity {{ display: flex; align-items: flex-end; gap: 3px; height: 60px; }}
      .gm-activity span {{ flex: 1; border-radius: 4px 4px 0 0; background: var(--purple-100);
        min-height: 3px; }}
      .gm-activity span.hot {{ background: var(--magenta-500); }}
      :root[data-theme="dark"] .gm-activity span {{ background: rgba(124,77,255,.28); }}
      .gm-output-values {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 6px 10px; max-height: 178px; overflow: auto; padding-right: 2px; }}
      .gm-output-row {{ display: grid; grid-template-columns: minmax(72px, 1fr) minmax(80px, 1.4fr) 28px;
        align-items: center; gap: 8px; width: 100%; border: 1px solid transparent;
        border-radius: 8px; background: transparent; color: var(--text); padding: 5px 6px;
        cursor: pointer; text-align: left; }}
      .gm-output-row:hover {{ background: var(--surface); border-color: var(--border); }}
      .gm-output-row.selected {{ background: rgba(109,53,232,.14); border-color: var(--purple-600); }}
      .gm-output-name {{ overflow: hidden; white-space: nowrap; text-overflow: ellipsis;
        color: var(--text-secondary); font-size: 11px; font-weight: 800; }}
      .gm-output-track {{ position: relative; height: 10px; border-radius: 999px;
        background: var(--surface); border: 1px solid var(--border); overflow: hidden; }}
      .gm-output-fill {{ position: absolute; top: 0; bottom: 0; border-radius: 999px;
        background: var(--magenta-500); min-width: 2px; }}
      .gm-output-track.centered .gm-output-fill {{ background: var(--purple-500); }}
      .gm-output-zero {{ display: none; position: absolute; top: -2px; bottom: -2px; left: 50%;
        width: 1px; background: var(--text-secondary); opacity: .7; z-index: 1; }}
      .gm-output-track.centered .gm-output-zero {{ display: block; }}
      .gm-output-number {{ justify-self: end; color: var(--text); font-size: 11px; font-weight: 900; }}
    </style>
    """


def apply_head() -> None:
    """Install fonts/CSS and the theme-init script once per page."""
    ui.add_head_html(global_css())


def set_theme(mode: str) -> None:
    """Apply 'system' | 'light' | 'dark' by setting data-theme on <html>."""
    ui.run_javascript(_theme_script(mode))


def _theme_script(mode: str) -> str:
    if mode == "system":
        return """
          const m = window.matchMedia('(prefers-color-scheme: dark)');
          document.documentElement.setAttribute('data-theme', m.matches ? 'dark' : 'light');
        """
    return f"document.documentElement.setAttribute('data-theme', '{mode}');"


def controller_image(mode: str) -> str:
    """Return the asset filename for the active theme (colors stay constant)."""
    theme = config.DARK_THEME if mode == "dark" else config.LIGHT_THEME
    return theme["controller_image"]
