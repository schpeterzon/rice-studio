"""Terminal colour palettes. The four rice themes are read from data/kitty-themes; the rest are
classics and the palettes of the ready-made looks."""
from pathlib import Path

RES = Path(__file__).resolve().parent.parent / "data"

RICE = {  # id -> (display name, kitty theme file)
    "day": ("Fjord Morning", "day.conf"),
    "night": ("Lantern Tide", "night.conf"),
    "neutral-moss": ("Moss & Stone", "neutral-moss.conf"),
    "neutral-slate": ("Slate Bauhaus", "neutral-slate.conf"),
}

def _p(name, bg, fg, accent, c):
    c = c.split()
    d = {"name": name, "background": bg, "foreground": fg, "cursor": fg, "accent": accent,
         "selection_background": c[8]}
    for i, v in enumerate(c):
        d[f"color{i}"] = "#" + v
    d["selection_background"] = d["color8"]
    return d

CLASSIC = {
    "mocha": _p("Catppuccin Mocha", "#1e1e2e", "#cdd6f4", "#cba6f7",
                "45475a f38ba8 a6e3a1 f9e2af 89b4fa f5c2e7 94e2d5 bac2de 585b70 f38ba8 a6e3a1 f9e2af 89b4fa f5c2e7 94e2d5 a6adc8"),
    "tokyo": _p("Tokyo Night", "#1a1b26", "#c0caf5", "#7aa2f7",
                "15161e f7768e 9ece6a e0af68 7aa2f7 bb9af7 7dcfff a9b1d6 414868 f7768e 9ece6a e0af68 7aa2f7 bb9af7 7dcfff c0caf5"),
    "gruvbox": _p("Gruvbox Dark", "#282828", "#ebdbb2", "#d79921",
                  "282828 cc241d 98971a d79921 458588 b16286 689d6a a89984 928374 fb4934 b8bb26 fabd2f 83a598 d3869b 8ec07c ebdbb2"),
    "nord": _p("Nord", "#2e3440", "#d8dee9", "#88c0d0",
               "3b4252 bf616a a3be8c ebcb8b 81a1c1 b48ead 88c0d0 e5e9f0 4c566a bf616a a3be8c ebcb8b 81a1c1 b48ead 8fbcbb eceff4"),
    "everforest": _p("Everforest", "#2d353b", "#d3c6aa", "#a7c080",
                     "475258 e67e80 a7c080 dbbc7f 7fbbb3 d699b6 83c092 d3c6aa 4f5b58 e67e80 a7c080 dbbc7f 7fbbb3 d699b6 83c092 d3c6aa"),
    "kanagawa": _p("Kanagawa", "#1f1f28", "#dcd7ba", "#7e9cd8",
                   "16161d c34043 76946a c0a36e 7e9cd8 957fb8 6a9589 c8c093 727169 e82424 98bb6c e6c384 7fb4ca 938aa9 7aa89f dcd7ba"),
    "rosedawn": _p("Rose Pine Dawn", "#faf4ed", "#575279", "#907aa9",
                   "f2e9e1 b4637a 286983 ea9d34 56949f 907aa9 d7827e 575279 9893a5 b4637a 286983 ea9d34 56949f 907aa9 d7827e 575279"),
}

# the palettes of the ready-made looks (looks.py)
def _l(name, bg, fg, accent, cursor, selection, c):
    return dict(_p(name, bg, fg, accent, c), cursor=cursor, selection_background=selection)

LOOK = {
    "depths": _l("Depths", "#04100f", "#d5ece6", "#00d4a8", "#ffb454", "#12433b",
        "12302c ff7a85 3ddc97 f2c572 4cc9f0 b6a1ff 00d4b0 b9d3cd 79a79e ff9aa2 7cf0bb ffd894 7ddcff cdbdff 5ff2d6 f1fffb"),
    "energy": _l("Energy", "#050a02", "#dfeccf", "#a4e400", "#c6ff3d", "#2c4207",
        "1a2410 ff5c57 a4e400 f4e04d 6fc3df d58cff 4fe0b0 c3d0b2 8aa36c ff8a80 c6ff3d fff27a 9adcf0 e5b3ff 86f5cf f8ffe9"),
    "hell": _l("Hell", "#0e0404", "#f3dcd0", "#ff6a2b", "#ffc24b", "#4a1710",
        "2b0f0c ff4336 c9b458 ffb13d ff8a4c e0607e f0a37a d9bdb0 b08274 ff7a66 e3d07a ffd27a ffab7a ff8fa6 ffc9a3 fff3ea"),
    "neptune": _l("Neptune", "#070b1d", "#d3dcff", "#7f9cf5", "#ff9e64", "#223066",
        "151c3a e07a8a 7fd1a8 e6c98a 7f9cf5 b49cff 5fd4c4 b8bdd6 8290d0 ff95a3 9ae8c0 f2dca8 9fb6ff ccb8ff 7fe8da eef0ff"),
    "glass": _l("Glass", "#000000", "#f2f5f7", "#5eead4", "#ffffff", "#2f4a48",
        "22282c ff8a93 8fe3b0 f3d58a 9cc9ff cdb8ff 5eead4 d5dbe0 b4bfc6 ffa9b0 b2f0ca ffe5ab bcdcff dfd0ff 93f5e6 ffffff"),
}

def _read_kitty(path):
    d = {}
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].startswith("#"):
            d[parts[0]] = parts[1]
    return d

def all_palettes():
    out = {}
    for pid, (name, fn) in RICE.items():
        f = RES / "kitty-themes" / fn
        if not f.exists():
            continue
        k = _read_kitty(f)
        d = {"name": name, "background": k["background"], "foreground": k["foreground"],
             "cursor": k.get("cursor", k["foreground"]), "accent": k.get("url_color", k.get("color4")),
             "selection_background": k.get("selection_background", k.get("color8"))}
        for i in range(16):
            d[f"color{i}"] = k[f"color{i}"]
        out[pid] = d
    out.update(CLASSIC)
    out.update(LOOK)
    return out

def palette_copy(pid):
    p = all_palettes().get(pid) or all_palettes()["night"]
    d = dict(p)
    d["base"] = pid
    return d
