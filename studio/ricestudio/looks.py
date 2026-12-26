"""Ready-made looks, fetch logos and fonts, to pick from in the preset editor and in the Fetch tab.

A look is a wallpaper, a terminal, a prompt and a fetch that belong together. The pictures and fonts are in
data/fetch, the colours in palettes.py. Nothing here changes the desktop: these functions only fill in
settings, which are written when a preset or the fetch is applied.
"""
import copy, os, socket

from . import core, fetch, palettes

LOGO_DIR, FONT_DIR = fetch.OWN / "logos", fetch.OWN / "fonts"
CACHY = "file:/usr/share/wallpapers/cachyos-wallpapers/Cachy depths 5K.png"

# "wallpaper": the first one that is installed. "{host}" is this computer's name. A look without its own word
# (Glass) uses the word that is already in the settings.
LOOKS = {
    "depths": {
        "name": "Depths", "about": "CachyOS teal glass with the Cachy cat",
        "wallpaper": (CACHY, "extra/flow"),
        "terminal": {"font": "Fira Code", "size": 12.5, "opacity": 0.6, "blur": 24, "kwin_blur": 4, "padding": 20, "tabs": "powerline"},
        "prompt": "informative",
        "logo": {"source": "image", "image": "cachy-cat.gif", "rows": 16, "gradient": "original", "effect": "gif", "seconds": 2.5},
        "info": {"style": "box", "frame": "#2c7a6d", "accent": "#00d4a8", "title": "{host}"},
        "labels": "#19f0c0 #14e6c8 #10dcd0 #0fd2d8 #18c8e0 #28bee8 #3cb6ee #52aef4 #68a8f8 #7ca4fa",
        "modules": "os kernel uptime packages de terminal font cpu gpu memory",
    },
    "energy": {
        "name": "Energy", "about": "Electric green on black",
        "wallpaper": ("detailed/dot-radar",),
        "terminal": {"font": "Hack", "size": 12, "opacity": 0.62, "blur": 24, "kwin_blur": 3, "padding": 18, "tabs": "slant"},
        "prompt": "lean",
        "logo": {"source": "image", "image": "energy-cat.png", "rows": 14, "gradient": "original", "effect": "glitch", "seconds": 1.2},
        "info": {"style": "tree", "frame": "#7d9c42", "accent": "#a4e400", "title": "charged"},
        "labels": "#c6ff3d #b8f52a #a4e400 #96d600 #88c800",
        "modules": "os kernel uptime packages terminal cpu gpu memory",
    },
    "hell": {
        "name": "Hell", "about": "Embers, from red to yellow, with a burning skull",
        "wallpaper": ("detailed/dot-eclipse",),
        "terminal": {"font": "MesloLGS Nerd Font Mono", "size": 12, "opacity": 0.62, "blur": 24, "kwin_blur": 3, "padding": 20, "tabs": "fade"},
        "prompt": "two-line",
        "logo": {"source": "image", "image": "hell-skull.gif", "rows": 15, "gradient": "original", "effect": "gif", "seconds": 2.5},
        "info": {"style": "lines", "frame": "#c9754f", "accent": "#ff6a2b", "title": ""},
        "labels": "#ffd75e #ffc24b #ffad3f #ff9838 #ff8332 #ff6e2d #ff5a2c #ff4a30",
        "modules": "os kernel uptime packages terminal cpu gpu memory",
    },
    "neptune": {
        "name": "Neptune", "about": "Deep blue with the planet",
        "wallpaper": ("detailed/dot-orbit",),
        "terminal": {"font": "FantasqueSansM Nerd Font Mono", "size": 14, "opacity": 0.58, "blur": 24, "kwin_blur": 4, "padding": 20, "tabs": "separator"},
        "prompt": "minimal",
        "logo": {"source": "image", "image": "neptune.png", "rows": 12, "gradient": "original", "effect": "decode", "seconds": 1.0},
        "info": {"style": "minimal", "frame": "#4a5aa0", "accent": "#7f9cf5", "title": "{host}"},
        "labels": "#5fd4ff #6cc4ff #7ab4ff #88a6ff #989aff #a890ff #b888ff #c882ff",
        "modules": "os kernel uptime packages terminal cpu gpu memory",
    },
    "glass": {
        "name": "Glass", "about": "Clear glass without blur, white and grey",
        "wallpaper": (CACHY, "extra/flow"),
        "terminal": {"font": "Fira Code", "size": 12.5, "opacity": 0.46, "blur": 0, "padding": 24, "tabs": "hidden"},
        "prompt": "minimal",
        "logo": {"source": "text", "font": "Damion-Regular.ttf", "rows": 9, "colors": ["#ffffff", "#5eead4"],
                 "gradient": "horizontal", "effect": "typewriter", "seconds": 0.8},
        "info": {"style": "minimal", "frame": "#9aa6ad", "accent": "#5eead4", "title": ""},
        "labels": "#5eead4",
        "modules": "os uptime packages cpu gpu memory",
    },
}

def _pic(name, file, rows):
    """The pictures are pixel art: sharp at exactly this number of lines."""
    gif = file.endswith(".gif")
    return {"name": name, "source": "image", "image": file, "rows": rows, "gradient": "original",
            "effect": "gif" if gif else "decode", "seconds": 2.5 if gif else 1.6}

def _word(name, word, font, rows, colors, gradient):
    return {"name": name, "source": "text", "text": word, "font": font, "rows": rows, "colors": colors.split(),
            "gradient": gradient, "effect": "decode", "seconds": 1.6}

LOGOS = {
    "cachy-cat": _pic("Cachy cat", "cachy-cat.gif", 16),
    "cachyos": _pic("CachyOS", "cachyos.png", 14),
    "cachyos-mint": _pic("CachyOS mint", "cachyos-mint.png", 14),
    "cachyos-hell": _pic("CachyOS hell", "cachyos-hell.png", 14),
    "cat-void": _pic("Void cat", "cat-void.gif", 14),
    "cat-ginger": _pic("Ginger cat", "cat-ginger.gif", 14),
    "cat-tuxedo": _pic("Tuxedo cat", "cat-tuxedo.gif", 14),
    "ufo-cat": _pic("UFO cat", "ufo-cat.gif", 15),
    "energy-cat": _pic("Energy cat", "energy-cat.png", 14),
    "energy-can": _pic("The can", "energy-can.png", 14),
    "bolt": _pic("Lightning bolt", "bolt.png", 14),
    "hell-skull": _pic("Burning skull", "hell-skull.gif", 15),
    "hell": _word("hell", "hell", "Creepster-Regular.ttf", 12, "#ffe27a #ff3b1f", "vertical"),
    "hell-rocker": _word("Hell", "Hell", "NewRocker-Regular.ttf", 12, "#ffe27a #ff3b1f", "vertical"),
    "neptune": _pic("Neptune", "neptune.png", 12),
    "host": _word("{host}", "{host}", "Damion-Regular.ttf", 10, "#8ff0a4 #99c1f1", "diagonal"),
    "tux": _pic("Tux", "tux.png", 14),
    "btw": _word("btw", "btw", "PressStart2P-Regular.ttf", 8, "#8ff0a4 #99c1f1", "diagonal"),
}

FONTS = {   # file -> (name, lines): fonts for your own word
    "Damion-Regular.ttf": ("Damion", 11),
    "BerkshireSwash-Regular.ttf": ("Berkshire Swash", 11),
    "Chicle-Regular.ttf": ("Chicle", 11),
    "Modak-Regular.ttf": ("Modak", 15),
    "Slackey-Regular.ttf": ("Slackey", 11),
    "Molle-Regular.ttf": ("Molle", 11),
    "Lobster-Regular.ttf": ("Lobster", 11),
    "RacingSansOne-Regular.ttf": ("Racing Sans One", 11),
    "LeckerliOne-Regular.ttf": ("Leckerli One", 11),
    "Shrikhand-Regular.ttf": ("Shrikhand", 11),
    "SpicyRice-Regular.ttf": ("Spicy Rice", 11),
    "OleoScript-Bold.ttf": ("Oleo Script", 11),
    "Creepster-Regular.ttf": ("Creepster", 12),
    "NewRocker-Regular.ttf": ("New Rocker", 12),
    "PressStart2P-Regular.ttf": ("Press Start 2P", 8),
}


def host():
    return socket.gethostname().split(".")[0] or "linux"

def _fill(text):
    return text.replace("{host}", host())

def _logo(d):
    """Logo settings with the real paths of the picture and the font."""
    out = {k: copy.copy(v) for k, v in d.items() if k != "name"}
    if "image" in out:
        out["image"] = str(LOGO_DIR / out["image"])
    if "font" in out:
        out["font"] = str(FONT_DIR / out["font"])
    if "text" in out:
        out["text"] = _fill(out["text"])
    return out

def logo_name(key):
    return _fill(LOGOS[key]["name"])

def short_font(font):
    """What a settings row shows for a ready-made font: its file name instead of the long path."""
    name = os.path.basename(font)
    return name if name in FONTS and font == str(FONT_DIR / name) else font

def full_font(text):
    return str(FONT_DIR / text) if text in FONTS else text


# ------------------------------------------------------------ filling in fetch settings
def use_theme(s, key):
    """A look's logo, colours, line style and choice of lines. Your labels, icons and their order stay."""
    L = LOOKS[key]
    s["logo"].update(_logo(L["logo"]), style="blocks")
    s["info"].update(L["info"], title=_fill(L["info"]["title"]), color_mode="cycle", palette=L["labels"].split())
    want = L["modules"].split()
    for m in s["modules"]:
        m["on"] = m["id"] in want

def use_logo(s, key):
    """Only the logo and its animation. The info lines stay."""
    s["logo"].update(_logo(LOGOS[key]), style="blocks")

def use_font(s, file):
    """Your own word in this font, with your own colours."""
    L = s["logo"]
    L.update(source="text", font=str(FONT_DIR / file), rows=FONTS[file][1])
    if L["gradient"] == "original":     # a picture's colours and frames mean nothing for a word
        L["gradient"] = "diagonal"
    if L["effect"] == "gif":
        L["effect"], L["seconds"] = "decode", 1.6

def _same(have, want):
    """Whether settings `have` contain everything in `want`. Files are compared by name, colours without case."""
    for k, v in want.items():
        h = have.get(k)
        if k in ("image", "font"):
            h, v = os.path.basename(str(h or "")), os.path.basename(v)
        elif k == "colors":
            h, v = [str(c).lower() for c in h or []], [c.lower() for c in v]
        if h != v:
            return False
    return True

def current_logo(s):
    """The ready-made logo in these settings, if they still show it (its animation may have been changed)."""
    L = s["logo"]
    for key, d in LOGOS.items():
        want = _logo(d)
        want = {k: want[k] for k in (("source", "image") if d["source"] == "image" else ("source", "text", "font", "colors", "gradient"))}
        if _same(L, want):
            return key
    return None

def current_font(s):
    f = os.path.basename(s["logo"].get("font") or "")
    return f if s["logo"]["source"] == "text" and f in FONTS else None

def current_theme(s):
    for key, d in LOOKS.items():
        want = _logo(d["logo"])
        want = {k: want[k] for k in ("source", "image", "font", "colors") if k in want}
        info = {k: v for k, v in d["info"].items() if k in ("style", "frame", "accent")}
        if _same(s["logo"], want) and _same(s["info"], info) and s["info"].get("palette") == d["labels"].split():
            return key
    return None


# ------------------------------------------------------------ filling in a preset
def wallpaper(key):
    """The look's wallpaper, or the app's closest one when it isn't installed."""
    choices = LOOKS[key]["wallpaper"]
    return next((c for c in choices if not c.startswith("file:") or os.path.exists(c[5:])), choices[-1])

def fetch_of(data):
    """A preset's own fetch settings, or a copy of the ones in use when it has none yet."""
    return fetch.merged(data["fetch"]) if (data.get("fetch") or {}).get("logo") else fetch.load_settings()

def set_fetch(data, s):
    data["fetch"] = {"mode": "generated", **{k: copy.deepcopy(s[k]) for k in ("logo", "info", "modules")}}

def use_look(data, key):
    """Fill preset data with a look: wallpaper on every screen, terminal, prompt and fetch. Desktop colours, icons,
    panels, the lock screen and rounded corners stay as they are in the preset."""
    L = LOOKS[key]
    data["desktop"]["wallpaper"] = {"all": wallpaper(key), "screens": {}}
    t = data["terminal"]
    t.update(L["terminal"], mode="generated", colors=palettes.palette_copy(key))
    fonts = core.monospace_fonts()
    if t["font"] not in fonts:
        t["font"] = "Fira Code" if "Fira Code" in fonts else fonts[0]
    data["shell"].update(mode="generated", prompt=L["prompt"])
    s = fetch_of(data)
    use_theme(s, key)
    set_fetch(data, s)

def current_look(data):
    """The look a preset was filled with, while its wallpaper, colours, prompt and fetch still match."""
    f, t = data.get("fetch") or {}, data["terminal"]
    key = t["colors"].get("base")
    if key not in LOOKS or t.get("mode") == "raw" or data["shell"].get("mode") == "raw" or not f.get("logo"):
        return None
    w = data["desktop"]["wallpaper"]
    ok = (w.get("all") == wallpaper(key) and not w.get("screens") and data["shell"].get("prompt") == LOOKS[key]["prompt"]
          and t.get("tabs") == LOOKS[key]["terminal"]["tabs"] and current_theme(f) == key)
    return key if ok else None
