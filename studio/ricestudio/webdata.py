"""What the web window draws: presets, lists and settings as plain data. Everything here runs without GTK."""
import copy, hashlib, json, os
from datetime import datetime
from pathlib import Path

from . import asciiart as aa
from . import core, details, fetch, lightdark, live, looks, palettes, watch

# pictures the page may ask for: token -> path. Nothing else is ever served from the disk.
PICTURES = {}
KINDS = {}          # settings of fetch logo -> what the page draws


def picture(path):
    """A token for this picture, for rice://app/img/TOKEN."""
    if not path or not os.path.exists(path):
        return None
    token = hashlib.sha1(f"{path}:{os.stat(path).st_mtime_ns}".encode()).hexdigest()[:20]
    PICTURES[token] = str(path)
    return token


def _hex(c):
    return None if c is None else "#%02x%02x%02x" % tuple(c[:3])


def main_screen():
    screens = core.screens()
    return screens[0] if screens else {"i": 0, "x": 0, "y": 0, "w": 1920, "h": 1080}


# ------------------------------------------------------------ fetch: logo and info lines as coloured text
HALF = {" ": (0, 0), "▀": (1, 0), "▄": (0, 1), "█": (1, 1)}

def logo_data(grid):
    """Half blocks become square pixels, two in a line of text. Braille and ASCII stay characters."""
    if not grid:
        return None
    w = max(len(r) for r in grid)
    if all(c[0] in HALF for r in grid for c in r):
        px = []
        for r in grid:
            r = list(r) + [[" ", None, None]] * (w - len(r))
            for half in (0, 1):
                px.append([_hex(c[1] if HALF[c[0]][half] else c[2]) for c in r])
        return {"w": w, "h": len(px), "px": [c for r in px for c in r]}
    return {"w": w, "h": len(grid) * 2, "text": [segments(r) for r in grid]}


def segments(cells):
    """[char, colour, …] cells as [text, colour] pieces."""
    out = []
    for c in cells:
        col = _hex(c[1])
        if out and (out[-1][1] == col or not c[0].strip()):
            out[-1][0] += c[0]
        else:
            out.append([c[0], col])
    return out


def basic(colors):
    """The 16 colours of a palette, by the number an escape code has for them."""
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    return {(30 if i < 8 else 82) + i: rgb(colors[f"color{i}"]) for i in range(16)}


def fetch_data(p, colors):
    """A fetch preview (fetch.preview) for the page."""
    if not p:
        return None
    info = "\n".join(p["info"]).rstrip("\n")
    key = json.dumps([info, colors.get("name"), [colors[f"color{i}"] for i in range(16)]])
    if key not in KINDS:
        while len(KINDS) > 60:
            KINDS.pop(next(iter(KINDS)))
        KINDS[key] = [segments(r) for r in aa.parse_ansi(info, basic(colors))]
    return {"logo": logo_data(p["logo"]), "info": KINDS[key]}


def fetch_preview(s, colors, font="", effect=True):
    d = fetch_data(fetch.preview(s, font), colors)
    d["effect"] = s["logo"].get("effect") or "none"
    d["seconds"] = s["logo"].get("seconds") or 0
    return d


# ------------------------------------------------------------ presets
def palette(colors, name=None):
    fg = colors["foreground"]
    return {"name": name or colors.get("name") or "Custom", "bg": colors["background"], "fg": fg,
            "accent": colors.get("accent") or colors["color4"], "cursor": colors.get("cursor") or fg,
            "c": [colors[f"color{i}"] for i in range(16)]}


def wall_data(choice, screen, folder, lock=False):
    path = core.resolve_wallpaper(choice, screen, lock, preset_dir=folder)
    d = {"pic": picture(path), "name": core.wallpaper_name(choice, folder)}
    if (choice or "").startswith("live:"):
        cfg = json.loads(choice[5:])
        d["scene"] = cfg.get("Scene") if cfg.get("Mode") == "scene" else None
        d["name"] = scene_name(d["scene"]) if d["scene"] else d["name"].replace("Live ASCII · ", "")
    return d


def scene_name(key):
    return next((n for k, n, _ in live.SCENES if k == key), key)


def panels(preset, screen):
    """The bars on this screen. None: the preset leaves them alone."""
    d = preset.data["desktop"]
    if d.get("global_theme") and d.get("global_layout"):
        lay = core.parse_lnf_layout(d["global_theme"])
    elif (preset.data.get("layout") or {}).get("captured"):
        lay = preset.layout_summary(core.screens())
    else:
        lay = None
    if not lay:
        return None
    return [{"at": p["location"], "size": p.get("thickness") or 44, "floating": bool(p.get("floating")), "fit": bool(p.get("fit")),
             "widgets": [w["name"] for w in p["widgets"]]} for p in lay["panels"] if p.get("screen", screen["i"]) == screen["i"]]


def look(preset, screen=None, lock=False, with_fetch=True):
    """Everything the painter needs to draw this preset on one screen."""
    d, data = preset.data["desktop"], preset.data
    s = screen or main_screen()
    t, sh = data["terminal"], data["shell"]
    raw = t.get("mode") == "raw"
    colors = t.get("colors") or palettes.palette_copy("night")
    sc = core.scheme_colors(d.get("colorscheme"))
    accent = d.get("accent") or sc["accent"]
    wall = d["wallpaper"]
    choice = d.get("lockscreen") if lock else (wall.get("screens") or {}).get(str(s["i"])) or wall.get("all")
    corners = t.get("rounded") and core.corners_ready()
    f = None
    if with_fetch:
        try:
            f = fetch_data(fetch.preview_of(preset), colors)
            if f:
                f["effect"] = data["fetch"]["logo"].get("effect") or "none"
        except Exception as e:      # a logo that can't be drawn must not hide the preset
            print("rice-studio: fetch preview:", e)
    scheme = core.color_schemes().get(d.get("colorscheme") or "")
    return {
        "id": preset.id, "name": preset.name, "about": data.get("description") or "", "builtin": data.get("builtin"),
        "wall": wall_data(choice, s, preset.path, lock), "scheme": scheme["name"] if scheme else "Your colours",
        "ui": {"dark": _dark(sc["window"]), "win": sc["window"], "side": sc["view"], "text": sc["window_fg"], "accent": accent,
               "panel": sc["header"], "panelText": sc["window_fg"]},
        "term": palette(colors), "raw": raw, "opacity": .95 if raw else t.get("opacity", 1), "blur": t.get("blur", 0),
        "font": "Your kitty config" if raw else t["font"], "size": 12.5 if raw else t["size"], "pad": 14 if raw else t["padding"],
        "radius": 8 if raw else t.get("radius", 12) if corners else 8 if t.get("titlebar") else 2,
        "border": 0 if raw else t.get("border") or 0, "borderColor": t.get("border_color"),
        "titlebar": bool(t.get("titlebar")) and not raw, "tabs": "powerline" if raw else t.get("tabs", "powerline"),
        "prompt": "raw" if sh.get("mode") == "raw" else sh.get("prompt", "informative"), "showUser": sh.get("show_user", True),
        "osIcon": sh.get("os_icon", True), "panels": panels(preset, s), "fetch": f, "ratio": s["w"] / s["h"],
    }


def _dark(color):
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return .3 * r + .59 * g + .11 * b < 128


def presets():
    out = []
    for p in core.list_presets():
        try:
            out.append(look(p))
        except Exception as e:
            print(f"rice-studio: {p.id}:", e)
    return out


def outside():
    """A look from outside Rice Studio that is on the desktop now."""
    o = watch.outside()
    if not o:
        return None
    d = o.data
    p = core.Preset(core.BACKUPS / d["from"]) if d.get("from") and (core.BACKUPS / d["from"]).exists() else o.point
    since = d.get("since") or ""
    return {"name": o.name, "seen": bool(d.get("seen")), "since": since[:16].replace("T", " "), "back": bool(p),
            "before": p.data.get("in_use") if p else None}


def home():
    """What the first page shows, and what the rail says."""
    return {"looks": presets(), "used": core.current_preset_id(), "outside": outside(), "since": _since()}


def _since():
    f = core.STATE / "current"
    if not f.exists():
        return ""
    t = datetime.fromtimestamp(f.stat().st_mtime)
    return t.strftime("%H:%M") if t.date() == datetime.now().date() else t.strftime("%-d %b, %H:%M")


def before_apply(preset):
    """The parts of a preset, which of them it has nothing for, and the programs it would install."""
    was = watch.before() or watch.guess()
    missing, unsaved = core.missing_parts(preset, was), core.missing_parts(preset)
    state, parts = preset.data.get("system"), []
    for pid, (title, sub) in core.PARTS.items():
        if pid in unsaved:
            sub = "Not saved in this look" if pid in missing else f"Not saved in this look, goes back to how it was before {was.name}"
        elif pid == "system" and state:
            sub = " · ".join(f"{what}: {value}" for what, value in details.summary(state, preset.path)[:3])
        parts.append({"id": pid, "title": title, "sub": sub, "off": pid in missing})
    return {"parts": parts, "programs": details.new_programs(preset)}


# ------------------------------------------------------------ restore points, schedule, live, fetch
def points():
    needed, out = watch.needed(), []
    ids = {p.id: p.name for p in core.list_presets()}
    for b in core.list_backups():
        used = b.data.get("in_use")
        out.append({"id": b.id, "why": b.data.get("description") or "Restore point", "at": b.data.get("created", "")[:19],
                    "used": ids.get(used) or used, "look": b.data.get("look"), "keep": bool(b.data.get("keep")), "needed": b.id in needed})
    return {"points": out, "max": core.MAX_BACKUPS, "watch": not watch.OFF.exists()}


def point_look(b):
    d = look(b)
    d["name"] = b.data.get("description") or "Restore point"
    return d


def schedule():
    s = core.load_schedule()
    ids = {(p.data.get("builtin") or p.id): p.id for p in core.list_presets()}
    slots = [{"time": x["time"], "preset": ids.get(x["preset"], x["preset"])} for x in s["slots"]]
    return {"enabled": bool(s["enabled"]), "slots": slots}


def live_page():
    media = [{"id": m["dir"], "name": m.get("name") or Path(m["dir"]).name, "thumb": picture(m["thumb"]), "lost": live.lost(m)} for m in live.media_library()]
    now = {}
    for screen, c in live.current().items():
        if c.get("plugin") == live.PLUGIN_ID:
            kind = c.get("Mode") or "scene"
            value = c.get("Scene") if kind == "scene" else str(Path(c["Anim"]).parent) if kind == "anim" else c.get("Video")
            now[str(screen)] = value if kind == "scene" or Path(value or "/-").exists() else "gone"      # its file was removed
    return {"settings": live.load_settings(), "media": media, "now": now, "screens": screen_list()}


def screen_list():
    return [{"i": s["i"], "label": core.screen_label(s), "ratio": s["w"] / s["h"], "h": s["h"]} for s in core.screens()]


def pairs(d):
    return [[k, v] for k, v in d.items()]


def fetch_lists():
    return {
        "themes": [{"id": k, "name": v["name"], "colors": v["labels"].split()} for k, v in looks.LOOKS.items()],
        "logos": [[k, looks.logo_name(k)] for k in looks.LOGOS], "fonts": [[k, n] for k, (n, _) in looks.FONTS.items()],
        "sources": pairs(fetch.SOURCES), "shapes": pairs(fetch.SHAPE_NAMES), "gradients": pairs(fetch.GRADIENTS),
        "effects": pairs(fetch.EFFECTS), "layouts": pairs(fetch.LAYOUTS), "start": pairs(fetch.START),
        "icons": {m[0]: m[2] for m in fetch.MODULES}, "fontDir": str(looks.FONT_DIR)}


def fetch_marks(s):
    return {"theme": looks.current_theme(s), "logo": looks.current_logo(s), "font": looks.current_font(s)}


def fetch_gallery(kind, s, colors):
    """{key: picture data} for the ready-made themes, logos, fonts or shapes. What can't be drawn is left out."""
    keys = {"themes": looks.LOOKS, "logos": looks.LOGOS, "fonts": looks.FONTS, "shapes": fetch.SHAPE_NAMES}[kind]
    out = {}
    for key in keys:
        t = copy.deepcopy(s)
        try:
            if kind == "themes":
                looks.use_theme(t, key)
                out[key] = fetch_preview(t, colors)
                continue
            if kind == "shapes":
                t["logo"].update(source="shape", shape=key, style="blocks", rows=10)
            else:
                (looks.use_logo if kind == "logos" else looks.use_font)(t, key)
            out[key] = logo_data(fetch.logo_grid(t["logo"]))
        except Exception as e:
            print(f"rice-studio: fetch {kind} {key}:", e)
    return out


# ------------------------------------------------------------ editor
def walls():
    s, out = main_screen(), {}
    for w in core.wallpaper_library():
        wide = s["w"] / s["h"] > 2
        out.setdefault(w["group"], []).append({"id": w["id"], "name": w["name"], "pic": picture(w["wide" if wide else "std"])})
    return [[g, items] for g, items in out.items()]


def choices():
    """What this computer has to choose from."""
    by_name = lambda items: sorted(items, key=lambda x: x[1].lower())
    return {
        "schemes": by_name([k, v["name"]] for k, v in core.color_schemes().items()),
        "themes": by_name([k, v["name"], bool(v["has_layout"])] for k, v in core.global_themes().items()),
        "icons": core.icon_themes(), "cursors": core.cursor_themes(), "styles": core.plasma_styles(),
        "decorations": [[[lib, th], name] for lib, th, name in core.decorations()],
        "fonts": core.monospace_fonts(), "palettes": [dict(palette(p, p["name"]), id=k) for k, p in palettes.all_palettes().items()],
        "looks": [[k, v["name"], picture(core.resolve_wallpaper(looks.wallpaper(k), main_screen()))] for k, v in looks.LOOKS.items()],
        "screens": screen_list(), "wobbly": [n for n, *_ in core.WOBBLY_SETS], "wobblySets": [list(w) for w in core.WOBBLY_SETS],
        "zsh": core.find_zsh() is not None, "zshHint": core.install_hint("zsh").split("   (")[0],
        "now": {"blur": core.blur_strength_state(), "move": core.moving_state(), "wobbly": core.wobbly_state()}}


def corners():
    state = core.corners_status()[0]
    get = state in ("missing", "outdated")
    return {"state": state, "on": bool(core.corners_state()[0]), "problem": core.corners_problem() if state != "ready" else "",
            "cmd": core.corners_install_cmd() if get else None, "url": core.CORNERS_URL, "ostree": core.package_manager() == "ostree"}


def editor(preset):
    """The parts of the editor's pages that depend on the preset."""
    data, d = preset.data, preset.data["desktop"]
    lay = data.get("layout") or {}
    captured = preset.layout_summary(core.screens()) if lay.get("captured") else None
    theme = core.parse_lnf_layout(d["global_theme"]) if d.get("global_theme") and d.get("global_layout") else None
    summ = theme or captured
    names = lambda ws: [w["name"] for w in ws if w["name"] != "Spacer"]
    bars = [{"title": f"{'Dock' if p.get('fit') else 'Bar'} at the {p['location']}", "screen": p.get("screen", 0), "widgets": names(p["widgets"]),
             "size": p.get("thickness")} for p in (summ or {}).get("panels", [])]
    desks = [] if theme or not captured else [
        {"screen": k["screen"], "widgets": ([core.plugin_name("plasmoids", k["own"], preset.path)] if k["own"] else []) + names(k["widgets"])}
        for k in captured["desktops"]]
    target = {"all": d["wallpaper"].get("all"), "lock": d.get("lockscreen"), **(d["wallpaper"].get("screens") or {})}
    return {"mode": lightdark.mode(d), "look": looks.current_look(data), "bars": bars, "desks": desks,
            "icons": preset.desktop_icons() if captured else [], "from": "theme" if theme else "saved" if captured else None,
            "at": (lay.get("captured_at") or "")[:16].replace("T", " "), "walls": {k: core.wallpaper_name(v, preset.path) for k, v in target.items()},
            "system": details.summary(data["system"], preset.path) if data.get("system") else None,
            "marks": fetch_marks(data["fetch"]) if (data.get("fetch") or {}).get("logo") else {}}


def copy_of(preset, data=None):
    w = core.Preset.__new__(core.Preset)
    w.path = preset.path
    w.data = copy.deepcopy(data or preset.data)
    return w
