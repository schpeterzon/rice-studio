"""The light/dark switch of a preset (Customize → Look).

Plasma has no setting of its own for this: the colour scheme decides, and Plasma tells GTK and sandboxed apps
whether it is a light or a dark one. Icons, Plasma styles and window borders are separate themes for light and
dark, though, and a light colour scheme alone leaves a dark panel dark. So the switch changes all of them.
"""
import re

from . import core

PARTS = ("colorscheme", "icons", "plasma_style", "decoration", "global_theme")
BREEZE = {"light": "BreezeLight", "dark": "BreezeDark"}
SVG = "__aurorae__svg__"
# Where a theme states its colours: file inside the theme, group, key. A border states the colour of its title.
COLOURS = {"colorscheme": ("", "Colors:Window", "BackgroundNormal"), "plasma_style": ("colors", "Colors:Window", "BackgroundNormal"),
           "aurorae": ("{}rc", "General", "ActiveTextColor")}
INSTALLED = {"colorscheme": core.color_schemes, "icons": core.icon_themes, "plasma_style": core.plasma_styles,
             "global_theme": core.global_themes,
             "aurorae": lambda: [t[len(SVG):] for _, t, _ in core.decorations() if t.startswith(SVG)]}
WORD = re.compile(r"(?:(?<![A-Za-z])(?i:light|dark)|(?<=[a-z0-9])(?:Light|Dark))(?![a-z])")   # WhiteSurDark, breeze-dark, not Lightly


def _split(name):
    """("WhiteSur-dark_x1.25") -> (["white", "sur", "x1.25"], "dark")"""
    name = name.replace("breezedark", "breeze-dark")
    found = WORD.findall(name)
    rest = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", WORD.sub(" ", name)).lower()
    return [w for w in re.split(r"[-_\s]+|\.(?=[a-z])", rest) if w], found[-1].lower() if found else None

def shade(kind, name):
    """'light', 'dark', or None for a theme that suits both. The colours in the theme say it better than its name:
    the Plasma style "WhiteSur" is a dark one, and "WhiteSur-alt" is the light one."""
    path = core.theme_path(kind, name)
    if path and kind in COLOURS:
        file, group, key = COLOURS[kind]
        try:
            text = (path / file.format(name) if file else path).read_text(errors="ignore")
            r, g, b = (int(x) for x in core.parse_ini(text)[(group,)][key].split(",")[:3])
            bright = r * 11 + g * 16 + b * 5 >= 192 * 32   # the limit Plasma itself goes by
            return "light" if bright != (kind == "aurorae") else "dark"
        except (OSError, KeyError, ValueError):
            pass
    return _split(name)[1]

def counterpart(kind, name, mode):
    """The light or dark version of an installed theme: itself if it fits already, None if there is none."""
    now = shade(kind, name)
    if now == mode or (now is None and kind in COLOURS):   # None: it follows the colour scheme
        return name
    words, found = _split(name)[0], []
    for other in INSTALLED[kind]():
        theirs, word = _split(other)
        fit = 2 * sum(w in words for w in theirs) - len(theirs)   # words they share, minus words only the other has
        suits = shade(kind, other)
        if suits in (mode, None) and (fit > 0 if kind in COLOURS else theirs == words):
            found.append((fit, suits == mode, word == mode, -len(other), other))
    return max(found)[-1] if found else None

def _shade(part, value):
    if part == "decoration":   # [library, theme]; Breeze and the like use the colour scheme
        return shade("aurorae", value[1][len(SVG):]) if value and value[1].startswith(SVG) else None
    return shade(part, value) if value else None

def _for_mode(part, value, mode):
    if not value:              # "Keep current", or no global theme
        return value
    if part == "decoration":
        if not value[1].startswith(SVG):
            return value
        name = counterpart("aurorae", value[1][len(SVG):], mode)
        return [value[0], SVG + name] if name else ["org.kde.breeze", "Breeze"]
    return counterpart(part, value, mode) or ("default" if part == "plasma_style" else value)

def _settled(part, value, mode):
    return _shade(part, value) in (mode, None) or _for_mode(part, value, mode) == value

def mode(desktop):
    """'light' or 'dark'. None if the preset mixes both, or if nobody knows its colour scheme here."""
    now = _shade("colorscheme", desktop.get("colorscheme"))
    return now if now and all(_settled(p, desktop.get(p), now) for p in PARTS) else None

def switch(desktop, to):
    """Make the desktop part of a preset light or dark; False if there is no colour scheme for that. The preset
    keeps what it had in both modes, so switching back returns to the same themes."""
    was, kept = _shade("colorscheme", desktop.get("colorscheme")), desktop.get("modes") or {}
    here = {p: desktop.get(p) for p in PARTS}
    before, there = kept.get(was) or {}, kept.get(to) or {}
    back = lambda p, v: p in there and before.get(p) == v and _settled(p, there[p], to)   # not changed by hand since
    new = {p: there[p] if back(p, v) else _for_mode(p, v, to) for p, v in here.items()}
    schemes = core.color_schemes()
    if new["colorscheme"] not in schemes or _shade("colorscheme", new["colorscheme"]) != to:
        if BREEZE[to] not in schemes:
            return False
        new["colorscheme"] = BREEZE[to]
    desktop.update(new)
    desktop["modes"] = {**kept, **({was: here} if was else {}), to: new}
    return True
