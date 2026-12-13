"""The "terminal" look for the Rice Studio window: monospace text, thin square frames,
a dot-matrix background and a few sharp accent colours, like a text-mode UI.

It is a single stylesheet loaded on top of libadwaita (and on top of the app's own CSS),
so turning it off just removes the stylesheet again. The choice is kept in ui.json.
"""
import json

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

from . import core

SETTINGS = core.DATA / "ui.json"

BG, PANEL, LINE, LINE_HI = "#09090b", "#0e0e11", "#2a2a2f", "#4a4a52"
FG, DIM = "#d6d6da", "#74747c"
BLUE, GREEN, ORANGE, RED = "#5aa9ff", "#5fd38d", "#f0a058", "#ff6b6b"
MONO = '"JetBrains Mono", "JetBrainsMono Nerd Font", "Fira Code", "Cascadia Mono", "Hack", "DejaVu Sans Mono", monospace'

CSS = f"""
:root {{
  --window-bg-color: {BG}; --window-fg-color: {FG};
  --view-bg-color: {PANEL}; --view-fg-color: {FG};
  --headerbar-bg-color: {BG}; --headerbar-fg-color: {FG}; --headerbar-backdrop-color: {BG};
  --headerbar-border-color: {LINE}; --headerbar-shade-color: transparent;
  --card-bg-color: {PANEL}; --card-fg-color: {FG}; --card-shade-color: transparent;
  --popover-bg-color: {PANEL}; --popover-fg-color: {FG}; --popover-shade-color: transparent;
  --dialog-bg-color: {PANEL}; --dialog-fg-color: {FG};
  --sidebar-bg-color: {BG}; --sidebar-fg-color: {FG};
  --accent-bg-color: {BLUE}; --accent-fg-color: #050508; --accent-color: {BLUE};
  --success-color: {GREEN}; --warning-color: {ORANGE};
  --destructive-color: {RED}; --error-color: {RED};
  --border-color: {LINE}; --window-radius: 0px;
}}

window, popover, dialog, sheet, toast {{ font-family: {MONO}; font-size: 10pt; }}
window.csd {{ border-radius: 0; outline: 1px solid {LINE}; outline-offset: -1px; }}

/* dot-matrix paper behind everything */
window.background {{
  background-color: {BG};
  background-image: radial-gradient(circle, alpha(white, 0.08) 0.9px, transparent 1.4px);
  background-size: 14px 14px;
}}
scrolledwindow > undershoot {{ background: none; box-shadow: none; }}

headerbar {{ background: {BG}; box-shadow: none; border-bottom: 1px solid {LINE}; min-height: 40px; }}
toolbarview > .top-bar.raised, toolbarview > .top-bar {{ box-shadow: none; background: {BG}; }}
banner > revealer > widget {{ background: alpha({ORANGE}, 0.10); color: {ORANGE}; border-bottom: 1px dashed alpha({ORANGE}, 0.5); }}

/* text */
.title-1, .title-2, .title-3, .title-4 {{ font-weight: 600; letter-spacing: 1px; }}
.title-1 {{ font-size: 15pt; }} .title-2 {{ font-size: 13pt; }}
preferencesgroup > box > box.header label {{ letter-spacing: 0; }}
preferencesgroup > box > box.header label.heading, preferencesgroup > box > box.header label.title {{ color: {DIM}; font-weight: 500; letter-spacing: 2px; font-size: 9pt; }}
.dim-label, .dimmed, .section-hint, row label.subtitle {{ color: {DIM}; opacity: 1; }}
.preset-title {{ color: {FG}; letter-spacing: 0.5px; }}
link, label link {{ color: {BLUE}; }}

/* buttons: outlined rectangles */
button, menubutton > button, dropdown > button, splitbutton > button {{
  border-radius: 0; background: transparent; box-shadow: inset 0 0 0 1px {LINE}; color: {FG};
  min-height: 26px; padding: 3px 12px;
}}
button:hover {{ background: alpha(white, 0.04); box-shadow: inset 0 0 0 1px {LINE_HI}; }}
button:active, button:checked {{ background: alpha({BLUE}, 0.12); }}
button.flat, button.image-button.flat, menubutton.flat > button {{ box-shadow: none; }}
button.flat:hover, menubutton.flat > button:hover {{ box-shadow: inset 0 0 0 1px {LINE}; }}
button.pill, menubutton.pill > button {{ border-radius: 0; padding: 5px 18px; }}
button.circular {{ border-radius: 0; }}
button.suggested-action {{ background: transparent; color: {BLUE}; box-shadow: inset 0 0 0 1px {BLUE}; }}
button.suggested-action:hover {{ background: alpha({BLUE}, 0.12); }}
button.suggested-action:active {{ background: alpha({BLUE}, 0.22); }}
button.destructive-action {{ background: transparent; color: {RED}; box-shadow: inset 0 0 0 1px alpha({RED}, 0.6); }}
button.destructive-action:hover {{ background: alpha({RED}, 0.10); }}
button:disabled {{ opacity: 0.45; }}
windowcontrols button {{ box-shadow: none; min-height: 22px; min-width: 22px; padding: 2px; }}
windowcontrols button > image {{ border-radius: 0; background: none; }}
windowcontrols button:hover > image {{ background: alpha(white, 0.08); }}

/* tab switcher: plain words, underline on the active one */
viewswitcher button.toggle {{ box-shadow: none; background: none; color: {DIM}; border-radius: 0; }}
viewswitcher button.toggle:hover {{ color: {FG}; background: none; }}
viewswitcher button.toggle:checked {{ color: {FG}; background: none; box-shadow: inset 0 -2px {BLUE}; }}
inline-view-switcher, inlineviewswitcher {{ border-radius: 0; }}
toggle-group, togglegroup {{ border-radius: 0; background: none; box-shadow: inset 0 0 0 1px {LINE}; }}
toggle-group > toggle, togglegroup > toggle {{ border-radius: 0; }}
toggle-group > toggle:checked, togglegroup > toggle:checked {{ background: alpha({BLUE}, 0.14); color: {FG}; box-shadow: inset 0 -2px {BLUE}; }}

/* frames, cards and lists */
.card, list.boxed-list, .boxed-list, list.content, .preview-frame {{
  border-radius: 0; background-color: {PANEL}; box-shadow: none; outline: 1px solid {LINE}; outline-offset: -1px;
}}
.card:hover {{ outline-color: {LINE_HI}; }}
list.boxed-list > row, .boxed-list > row {{ border-radius: 0; border-bottom: 1px solid alpha({LINE}, 0.6); }}
list.boxed-list > row:last-child, .boxed-list > row:last-child {{ border-bottom: none; }}
row {{ border-radius: 0; }}
row:hover {{ background-color: alpha(white, 0.025); }}
row.expander list {{ background: none; }}
separator {{ background: {LINE}; }}

/* the preset gallery */
.preset-card, .preset-card picture {{ border-radius: 0; }}
.badge {{ background: {BG}; color: {GREEN}; border-radius: 0; box-shadow: inset 0 0 0 1px {GREEN}; letter-spacing: 1px; }}
.chip {{ background: none; border-radius: 0; color: {DIM}; box-shadow: inset 0 0 0 1px {LINE}; }}
.wall-btn, .wall-btn picture, .palette-btn {{ border-radius: 0; }}
.wall-btn.selected, .palette-btn.selected {{ box-shadow: inset 0 0 0 1px {BLUE}; background: alpha({BLUE}, 0.10); }}
.fetch-preview {{ border-radius: 0; background: {BG}; outline: 1px solid {LINE}; outline-offset: -1px; }}
.media-thumb {{ border-radius: 0; }}
.log-view, textview, textview text {{ background: {BG}; font-family: {MONO}; }}

/* inputs */
entry, spinbutton, row.entry, passwordentry {{ border-radius: 0; }}
entry, spinbutton {{ background: {BG}; box-shadow: inset 0 0 0 1px {LINE}; }}
entry:focus-within, spinbutton:focus-within {{ box-shadow: inset 0 0 0 1px {BLUE}; outline: none; }}
spinbutton > button {{ box-shadow: none; }}
row spinbutton, row spinbutton:focus-within {{ background: none; box-shadow: none; }}
switch {{ border-radius: 0; background: alpha(white, 0.08); box-shadow: inset 0 0 0 1px {LINE}; }}
switch:checked {{ background: alpha({BLUE}, 0.85); box-shadow: none; }}
switch > slider {{ border-radius: 0; box-shadow: none; background: {FG}; min-width: 16px; min-height: 16px; }}
switch:checked > slider {{ background: #050508; }}
checkbutton > check, check {{ border-radius: 0; }}
radio {{ border-radius: 0; }}
scale > trough, progressbar > trough, levelbar > trough {{ border-radius: 0; }}
scale > trough > highlight, progressbar > trough > progress {{ border-radius: 0; background: {BLUE}; }}
scale > trough > slider {{ border-radius: 0; box-shadow: none; min-width: 10px; min-height: 16px; background: {FG}; }}
spinner {{ color: {BLUE}; }}
colorswatch, colorswatch > overlay, button.color > colorswatch {{ border-radius: 0; }}

/* overlays */
popover > contents, popover > arrow {{ border-radius: 0; background: {PANEL}; box-shadow: none; outline: 1px solid {LINE_HI}; outline-offset: -1px; }}
popover.menu modelbutton {{ border-radius: 0; }}
popover.menu modelbutton:hover {{ background: alpha({BLUE}, 0.12); }}
floating-sheet > sheet, bottom-sheet > sheet, dialog.alert floating-sheet > sheet {{ border-radius: 0; box-shadow: none; outline: 1px solid {LINE_HI}; outline-offset: -1px; }}
dialog.alert .response-area > button {{ border-radius: 0; }}
toast {{ border-radius: 0; background: {PANEL}; color: {FG}; box-shadow: none; outline: 1px solid {LINE_HI}; outline-offset: -1px; }}
tooltip, tooltip.background {{ border-radius: 0; background: {PANEL}; box-shadow: none; border: 1px solid {LINE_HI}; }}
scrollbar slider {{ border-radius: 0; min-width: 4px; min-height: 4px; background: alpha(white, 0.18); }}
statuspage > scrolledwindow > viewport > box > clamp > box > .title {{ letter-spacing: 3px; }}
"""

_provider = None


def enabled():
    try:
        return json.loads(SETTINGS.read_text()).get("skin", "terminal") == "terminal"
    except Exception:
        return True


def _save(on):
    try:
        d = json.loads(SETTINGS.read_text())
    except Exception:
        d = {}
    d["skin"] = "terminal" if on else "classic"
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(d, indent=2))


def apply(on=None, save=False):
    """Load or unload the terminal stylesheet. on=None means use the saved choice."""
    global _provider
    if on is None:
        on = enabled()
    if save:
        _save(on)
    display = Gdk.Display.get_default()
    if on and _provider is None:
        _provider = Gtk.CssProvider()
        _provider.load_from_string(CSS)
        # USER priority sits above libadwaita and above the app's own APPLICATION-level CSS
        Gtk.StyleContext.add_provider_for_display(display, _provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    elif not on and _provider is not None:
        Gtk.StyleContext.remove_provider_for_display(display, _provider)
        _provider = None
    Adw.StyleManager.get_default().set_color_scheme(
        Adw.ColorScheme.FORCE_DARK if on else Adw.ColorScheme.DEFAULT)
    return on
