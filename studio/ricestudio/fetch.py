"""fastfetch configurator: the logo (shape, text, picture or distro logo, colours, animation) and the
info lines (layout style, icons, labels, order, colours).

Applying writes ~/.config/fastfetch/config.jsonc (your previous config is backed up first), the logo as
ANSI text next to it, and the animation frames for `rice-fetch`, which shows the info with the
logo animating in place. Plain `fastfetch` keeps working and shows the still logo.
"""
import copy, json, os, re, shutil, subprocess, tempfile, time
from pathlib import Path

from . import asciiart as aa
from . import core

FF_DIR = core.CFG / "fastfetch"
FF_CONF = FF_DIR / "config.jsonc"
LOGO_FILE = FF_DIR / "rice-logo.txt"
FDATA = core.DATA / "fetch"
SETTINGS = FDATA / "settings.json"
ANIM = FDATA / "anim.json"
BACKUPS = FDATA / "backups"
PICTURES = FDATA / "pictures"        # logo files that came with a preset from another computer
OWN = core.RES / "fetch"             # logo pictures and fonts that come with the app
FILES = (FF_CONF, LOGO_FILE, ANIM)   # what Apply writes, apart from the settings
ORIGINAL = FF_DIR / "config.jsonc.before-rice-studio"
MARK = "// Made by Rice Studio (Fetch tab). Your previous config: config.jsonc.before-rice-studio"
FPS = 24

# id, label, Nerd Font icon, fastfetch module
MODULES = [
    ("user", "user", "", {"type": "title", "format": "{user-name}"}),
    ("host", "host", "\U000f01c5", {"type": "title", "format": "{host-name}"}),
    ("os", "distro", core.ICONS.get("os", ""), {"type": "os"}),
    ("kernel", "kernel", "", {"type": "kernel"}),
    ("uptime", "uptime", "\U000f0150", {"type": "uptime"}),
    ("age", "os age", "\U000f199f", {"type": "command", "text": "echo \"$(( ($(date +%s) - $(stat -c %W /)) / 86400 )) days\""}),
    ("packages", "packages", "\U000f03d6", {"type": "packages"}),
    ("shell", "shell", "", {"type": "shell"}),
    ("de", "desktop", "\U000f01c4", {"type": "de"}),
    ("wm", "wm", "", {"type": "wm"}),
    ("terminal", "terminal", "", {"type": "terminal"}),
    ("font", "font", "", {"type": "terminalfont"}),
    ("cpu", "cpu", "", {"type": "cpu"}),
    ("gpu", "gpu", "\U000f0379", {"type": "gpu"}),
    ("memory", "memory", "", {"type": "memory"}),
    ("disk", "disk", "\U000f02ca", {"type": "disk", "folders": "/"}),
    ("display", "display", "\U000f0379", {"type": "display"}),
    ("battery", "battery", "\U000f0079", {"type": "battery"}),
    ("localip", "local ip", "\U000f0a5f", {"type": "localip"}),
    ("media", "playing", "\U000f075a", {"type": "media"}),
    ("colors", "colours", "", {"type": "colors", "symbol": "circle"}),
]
MOD = {m[0]: m for m in MODULES}
DEFAULT_ON = {"user", "host", "os", "kernel", "uptime", "packages", "shell", "de", "terminal", "cpu", "gpu", "memory"}

SOURCES = {"shape": "Built-in shape", "text": "Text", "image": "Picture or GIF", "distro": "Distro logo (fastfetch's)", "none": "No logo"}
GRADIENTS = {"diagonal": "Diagonal", "horizontal": "Left to right", "vertical": "Top to bottom", "original": "Keep the original colours"}
LAYOUTS = {"box": "Box ╭─╮", "tree": "Tree ├─", "panel": "Panel with dotted leaders", "lines": "Lines │", "minimal": "Icons only"}
SHAPE_NAMES = {"orbit": "Orbit (planet and ring)", "eye": "Eye", "ring": "Ring", "sun": "Sun", "diamond": "Diamond",
               "wave": "Waves", "mountain": "Mountain and sun", "bowl": "Rice bowl"}
EFFECTS = dict(aa.EFFECTS, gif="Play the GIF's own frames")


def default_settings():
    return {
        "logo": {"source": "shape", "shape": "orbit", "text": "RICE", "font": "sans:bold", "image": "", "style": "blocks",
                 "rows": 10, "colors": ["#7aa2f7", "#bb9af7"], "gradient": "diagonal", "effect": "decode",
                 "seconds": 1.6, "padding": [1, 2, 3]},
        "info": {"style": "box", "color_mode": "cycle", "accent": "#7aa2f7", "frame": "#565f89", "title": "system",
                 "palette": ["#f7768e", "#9ece6a", "#e0af68", "#7aa2f7", "#bb9af7", "#7dcfff"]},
        "modules": [{"id": m[0], "label": m[1], "icon": m[2], "on": m[0] in DEFAULT_ON} for m in MODULES],
    }

START = {"anim": "Animated logo (rice-fetch)", "still": "Still logo (fastfetch)", "off": "Nothing"}
BEGIN, END = "# >>> Rice Studio: fetch on terminal start", "# <<< Rice Studio: fetch on terminal start <<<"
# what older ~/.zshrc files (and other setups) ran on start; replaced by the managed block
LEGACY_ZSH = [re.compile(r"^\[\[ -o login && \$SHLVL -le 2 \]\] && fastfetch.*\n?", re.M),
              re.compile(r"^# system info on login shells.*\n(?:.*\n){0,4}?fi\n?", re.M)]

def start_mode():
    try:
        return json.loads(SETTINGS.read_text()).get("start", "anim")
    except (OSError, ValueError):
        return "anim"

def _block(text, body, comment="#"):
    """text with the managed block replaced (or appended) and older start-up fetch lines removed."""
    blk = f"{BEGIN} (Rice Studio → Fetch → When a terminal opens) >>>\n{body}{END}\n"
    pat = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", re.S)
    if pat.search(text):
        return pat.sub(lambda _: blk, text, count=1)
    for lp in LEGACY_ZSH if comment == "#z" else []:
        text = lp.sub("", text)
    return text.rstrip("\n") + "\n\n" + blk

def install_start_hook(mode=None, log=print):
    """Make new terminals show the chosen fetch: a managed block in ~/.zshrc and, when fish is used
    (CachyOS greets with plain fastfetch), a fish_greeting at the end of config.fish."""
    mode = mode or start_mode()
    cmd = {"anim": "rice-fetch", "still": "fastfetch", "off": ""}[mode]
    zrc = core.HOME / ".zshrc"
    if zrc.exists():
        zbody = (f"if [[ -o login && $SHLVL -le 2 ]]; then\n"
                 f"  if command -v rice-fetch >/dev/null; then rice-fetch; else fastfetch --logo-type small 2>/dev/null; fi\nfi\n"
                 if mode == "anim" else
                 "[[ -o login && $SHLVL -le 2 ]] && fastfetch 2>/dev/null\n" if mode == "still" else ": # nothing\n")
        old = zrc.read_text(errors="replace")
        new = _block(old, zbody, "#z")
        if new != old:
            zrc.write_text(new)
    fish = core.CFG / "fish/config.fish"
    if fish.exists() or os.path.basename(os.environ.get("SHELL", "")) == "fish":
        fbody = "function fish_greeting\n" + (f"    {cmd}\n" if cmd else "") + "end\n"
        old = fish.read_text(errors="replace") if fish.exists() else ""
        new = _block(old, fbody)
        if new != old:
            fish.parent.mkdir(parents=True, exist_ok=True)
            fish.write_text(new)
    log(f"New terminals show: {START[mode].lower()}")

def has_start_hook():
    return any(f.exists() and BEGIN in f.read_text(errors="replace") for f in (core.HOME / ".zshrc", core.CFG / "fish/config.fish"))

def remove_start_hook(log=print):
    """Take the managed block, and the blank line above it, out again and leave the rest as it was."""
    pat = re.compile(r"((?<=\n)\n)?" + re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", re.S)
    for f in (core.HOME / ".zshrc", core.CFG / "fish/config.fish"):
        old = f.read_text(errors="replace") if f.exists() else ""
        new = pat.sub("", old)
        if new == old:
            continue
        if new.strip():
            f.write_text(new)
        else:
            f.unlink()   # nothing else in it: it was made for the block
        log(f"{f.name}: no longer shows the fetch on terminal start")

def merged(saved):
    """Saved settings on top of the defaults (older files lack newer keys and info lines)."""
    s, saved = default_settings(), copy.deepcopy(saved)
    s["logo"].update(saved.get("logo") or {})
    s["info"].update(saved.get("info") or {})
    s["start"] = saved.get("start", "anim")
    if saved.get("modules"):
        known = {m["id"] for m in saved["modules"]}
        s["modules"] = [m for m in saved["modules"] if m["id"] in MOD] + [m for m in s["modules"] if m["id"] not in known]
    return s

def load_settings():
    try:
        return merged(json.loads(SETTINGS.read_text()))
    except (ValueError, OSError):
        return default_settings()

def save_settings(s):
    FDATA.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=2, ensure_ascii=False))

def set_start(mode, log=print):
    """Change only what new terminals show. Edits that are not applied yet stay out of the saved settings."""
    s = load_settings()
    s["start"] = mode
    save_settings(s)
    install_start_hook(mode, log)

def stamp():
    """Changes whenever the saved settings do: a preset, a restore point or the command line can write them too."""
    try:
        return SETTINGS.stat().st_mtime_ns
    except OSError:
        return 0


# ------------------------------------------------------------ logo
def find_file(path, preset_dir=None):
    """A logo's picture or font file, found again on another computer or after a reinstall. A font name
    without a slash (sans:bold) comes back unchanged, and so does a file that is nowhere to be found."""
    path = str(path or "")
    if "/" not in path:
        return path
    p = Path(path)
    tries = [core.locate(path)] + ([Path(preset_dir) / "assets/fetch" / p.name] if preset_dir else []) + [PICTURES / p.name]
    if p.parent.name in ("logos", "fonts", "fetch-logos"):
        tries += [OWN / "logos" / p.name, OWN / "fonts" / p.name]
    return next((str(t) for t in tries if t and t.exists()), path)

def logo_grid(L, frame=None):
    src = L["source"]
    if src == "none":
        return None
    if src == "distro":
        g = aa.distro_logo(small=int(L.get("rows", 10)) < 9)
        return g if L["gradient"] == "original" else aa.colorize(g, L["colors"], L["gradient"])
    rows = int(L.get("rows", 10))
    if src == "text":
        px = aa.pixels_from_text(L.get("text") or "RICE", rows, find_file(L.get("font")) or "sans:bold")
    elif src == "image":
        pic = find_file(L.get("image"))
        if not pic:
            raise RuntimeError("Choose a picture for the logo")
        if not Path(pic).exists():
            raise RuntimeError(f"The picture {Path(pic).name} is gone, choose another one for the logo")
        px = aa.pixels_from_image(pic, rows, frame)
    else:
        px = aa.pixels_from_shape(L.get("shape", "orbit"), rows)
    g = aa.grid_from_pixels(px, L.get("style", "blocks"))
    if src == "image" and L["gradient"] == "original":
        return g
    return aa.colorize(g, L["colors"], "horizontal" if L["gradient"] == "original" else L["gradient"])

def build_logo(L):
    """{'width', 'height', 'frames': [ansi lines], 'loop': bool}. The last frame is the still logo."""
    g = logo_grid(L)
    if g is None:
        return {"width": 0, "height": 0, "frames": [[]], "loop": False}
    g = aa.pad(g)
    H, W = len(g), len(g[0])
    eff = L.get("effect", "none")
    count = aa.image_frame_count(find_file(L["image"])) if eff == "gif" and L["source"] == "image" else 1
    if count > 1:
        n = min(48, count)
        grids = []
        for i in range(n):
            gi = aa.pad(logo_grid(L, frame=i))
            grids.append([(r + [[" ", None, None]] * W)[:W] for r in (gi + [[[" ", None, None]] * W] * H)[:H]])
        return {"width": W, "height": H, "frames": [aa.to_ansi(x, W) for x in grids], "loop": True}
    frames = aa.animate(g, eff if eff != "gif" else "none", float(L.get("seconds", 1.6)), FPS, L.get("colors"))
    return {"width": W, "height": H, "frames": [aa.to_ansi(f, W) for f in frames], "loop": eff in aa.LOOPING}


# ------------------------------------------------------------ info lines -> fastfetch config
def _ff(hexc):
    r, g, b = aa.hex_rgb(hexc)
    return f"38;2;{r};{g};{b}"

def modules_config(s):
    info = s["info"]
    mods = [m for m in s["modules"] if m.get("on")]
    if not mods:
        return []
    K = max(len(m["label"]) for m in mods)
    pal = info.get("palette") or [info["accent"]]
    def col(i):
        return "{#" + _ff(pal[i % len(pal)] if info.get("color_mode") == "cycle" else info["accent"]) + "}"
    style = info.get("style", "box")
    title = info.get("title") or ""
    out = []
    if style == "box":
        out.append({"type": "custom", "key": "╭" + "─" * (K + 3) + "╮"})
    elif style == "tree":
        out.append({"type": "custom", "key": "┌─" + (f" {title} " if title else "") + "─" * 4})
    elif style == "panel":
        out.append({"type": "custom", "key": "┌ " + "{#" + _ff(info["accent"]) + "}" + (title or "system") + " {#keys}" + "─" * max(4, K + 6 - len(title or "system")) + "┐"})
    for i, m in enumerate(mods):
        e = copy.deepcopy(MOD[m["id"]][3])
        c, ic, lb = col(i), m.get("icon", ""), m["label"]
        if style == "box":
            e["key"] = f"│ {c}{ic} {lb.ljust(K)}{{#keys}}│"
        elif style == "tree":
            e["key"] = ("└" if i == len(mods) - 1 else "├") + f" {c}{ic} {{#keys}}{lb.ljust(K)}"
        elif style == "panel":
            e["key"] = f"│ {c}{ic} {{#keys}}{lb} " + "·" * (K - len(lb) + 2)
        elif style == "lines":
            e["key"] = f"{c}{ic}  {{#keys}}{lb.ljust(K)}"
        else:
            e["key"] = f"{c}{ic}"
        out.append(e)
    if style == "box":
        out.append({"type": "custom", "key": "╰" + "─" * (K + 3) + "╯"})
    elif style == "panel":
        out.append({"type": "custom", "key": "└" + "─" * (K + 7) + "┘"})
    return out

def fastfetch_config(s, logo, logo_path):
    L, info = s["logo"], s["info"]
    sep = {"lines": " │ ", "minimal": "  ", "panel": " ", "tree": "  "}.get(info.get("style"), " ")
    cfg = {"$schema": "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json"}
    if logo["width"]:
        t, l, r = (L.get("padding") or [1, 2, 3]) + [0] * (3 - len(L.get("padding") or []))
        cfg["logo"] = {"type": "file-raw", "source": str(logo_path), "width": logo["width"], "height": logo["height"],
                       "padding": {"top": t, "left": l, "right": r}}
    else:
        cfg["logo"] = {"type": "none"}
    cfg["display"] = {"separator": sep, "color": {"keys": _ff(info.get("frame", "#565f89"))}}
    cfg["modules"] = modules_config(s)
    return MARK + "\n" + json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"

def anim_json(s, logo, config_path):
    p = (s["logo"].get("padding") or [1, 2, 3]) + [0, 0, 0]
    return {"version": 1, "config": str(config_path), "marker": MARK, "fps": FPS, "pad": p[:3] if logo["width"] else [0, 0, 0],
            "width": logo["width"], "height": logo["height"], "loop": logo["loop"],
            "seconds": float(s["logo"].get("seconds", 1.6)), "frames": logo["frames"]}


# ------------------------------------------------------------ write / preview / restore
def write_files(s, folder):
    """Write config, logo and animation into `folder` (a temp dir for previews). Returns the anim path."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    logo = build_logo(s["logo"])
    lp, cp, ap = folder / "rice-logo.txt", folder / "config.jsonc", folder / "anim.json"
    lp.write_text("\n".join(logo["frames"][-1]) + "\n")
    cp.write_text(fastfetch_config(s, logo, lp))
    ap.write_text(json.dumps(anim_json(s, logo, cp), ensure_ascii=False))
    return ap

def preview_dir():
    d = Path(tempfile.gettempdir()) / f"rice-fetch-preview-{core.HOME.name}"
    d.mkdir(exist_ok=True)
    return d

def _keep_config(log):
    """Before the config is replaced: the first one that is your own is kept for good, the others as dated copies."""
    if not FF_CONF.exists():
        return
    if not is_applied() and not ORIGINAL.exists():
        shutil.copy2(FF_CONF, ORIGINAL)
        log(f"Your previous fastfetch config is saved as {ORIGINAL.name}")
    BACKUPS.mkdir(parents=True, exist_ok=True)
    shutil.copy2(FF_CONF, BACKUPS / time.strftime("config-%Y%m%d-%H%M%S.jsonc"))
    for old in sorted(BACKUPS.glob("config-*.jsonc"))[:-20]:
        old.unlink()

def apply(s, log=print):
    if not shutil.which("fastfetch"):
        log("Note: fastfetch is not installed yet (it comes with ./setup.sh --shell)")
    logo = build_logo(s["logo"])   # first: nothing is touched when the logo can't be drawn
    FF_DIR.mkdir(parents=True, exist_ok=True)
    _keep_config(log)
    LOGO_FILE.write_text("\n".join(logo["frames"][-1]) + "\n")
    FF_CONF.write_text(fastfetch_config(s, logo, LOGO_FILE))
    FDATA.mkdir(parents=True, exist_ok=True)
    ANIM.write_text(json.dumps(anim_json(s, logo, FF_CONF), ensure_ascii=False))
    save_settings(s)
    install_start_hook(s.get("start", "anim"), log)
    log("fastfetch config written. Run rice-fetch (animated) or fastfetch (still logo)")

def restore_original(log=print):
    if ORIGINAL.exists():
        shutil.copy2(ORIGINAL, FF_CONF)
        log("Your previous fastfetch config is back")
    elif FF_CONF.exists() and FF_CONF.read_text(errors="replace").startswith("// Made by Rice Studio"):
        FF_CONF.unlink()
        log("Removed the Rice Studio fastfetch config (fastfetch uses its defaults again)")
    if ANIM.exists():
        ANIM.unlink()

def is_applied():
    return FF_CONF.exists() and FF_CONF.read_text(errors="replace").startswith("// Made by Rice Studio")


# ------------------------------------------------------------ in presets and restore points
# preset.json "fetch": {"mode": "generated" | "raw", "logo", "info", "modules"}. Presets without it leave the
# fetch alone. "raw" is an exact copy of the files in cli/fastfetch/ (restore points, and a config of your own).
def capture(dest, exact=False):
    """The fetch as it is now, for preset.json: settings that can be edited, or an exact copy of the files."""
    ours, out = is_applied(), {"mode": "raw"}
    if ours or (exact and SETTINGS.exists()):
        s = load_settings()
        out.update({k: s[k] for k in ("logo", "info", "modules")})
    if ours and not exact:
        return dict(out, mode="generated")
    folder = Path(dest) / "cli/fastfetch"
    for f in FILES if ours else (FF_CONF,):
        if f.exists():
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, folder / f.name)
    return out

def _made_here(folder):
    """Whether an exact copy fits this computer: the files we write contain the path of the home folder."""
    try:
        return json.loads((folder / ANIM.name).read_text()).get("config") == str(FF_CONF)
    except (OSError, ValueError):
        return True

def _keep_file(path, preset_dir):
    """A picture or font that only the preset has is copied out of it, so the logo survives deleting the preset."""
    p = Path(path)
    if "/" not in path or Path(preset_dir) not in p.parents:
        return path
    PICTURES.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, PICTURES / p.name)
    return str(PICTURES / p.name)

def use_saved(d, preset_dir, log=print):
    """Apply what capture() or the preset editor saved. What new terminals show (animated, still or nothing)
    is not part of a preset and stays as it is."""
    s = dict(merged(d), start=start_mode())
    folder = Path(preset_dir) / "cli/fastfetch"
    if d.get("mode") != "raw" or (d.get("logo") and not _made_here(folder)):
        for key in ("image", "font"):
            s["logo"][key] = _keep_file(find_file(s["logo"].get(key), preset_dir), preset_dir)
        apply(s, log)
        return
    _keep_config(log)
    if (folder / FF_CONF.name).exists():
        FF_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(folder / FF_CONF.name, FF_CONF)
    elif is_applied():
        FF_CONF.unlink()   # there was no config of your own: fastfetch uses its defaults again
    for f in (LOGO_FILE, ANIM):
        if is_applied() and (folder / f.name).exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(folder / f.name, f)
    if not is_applied() and ANIM.exists():
        ANIM.unlink()
    if d.get("logo"):
        save_settings(s)
    log("Your saved fetch is back")


# ------------------------------------------------------------ drawing it in the preset editor
_previews = {}

def preview(s, font=""):
    """What a new terminal shows, for render.draw_terminal(): the logo's cells, the space around them and this
    computer's info lines. font is what the terminal font line says."""
    s = merged(s)
    key = json.dumps([s["logo"], s["info"], s["modules"], font])
    if key not in _previews:
        g = logo_grid(s["logo"])
        cfg = json.loads(fastfetch_config(s, {"width": 0}, "").split("\n", 1)[1])
        known = {"terminal": "kitty", "terminalfont": font, "shell": "zsh"}    # fastfetch would describe this app
        for m in cfg["modules"]:
            if known.get(m["type"]):
                m["type"], m["format"] = "custom", known[m["type"]]
        with tempfile.NamedTemporaryFile("w", suffix=".jsonc", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False)
            f.flush()
            info = info_lines(f.name) if cfg["modules"] else [""]
        while len(_previews) > 40:
            _previews.pop(next(iter(_previews)))
        _previews[key] = {"logo": aa.pad(g) if g else None, "pad": ((s["logo"].get("padding") or [1, 2, 3]) + [0, 0, 0])[:3], "info": info}
    return _previews[key]

def preview_of(preset):
    """preview() of a preset's own fetch. None when it has none, or only a copy of a config that isn't ours."""
    d, t = preset.data.get("fetch") or {}, preset.data["terminal"]
    if not d.get("logo"):
        return None
    s = merged(d)
    for key in ("image", "font"):
        s["logo"][key] = find_file(s["logo"].get(key), preset.path)
    return preview(s, f"{t.get('font', '')} ({t.get('size', 12.5):g}pt)")


# ------------------------------------------------------------ composing (same layout rice-fetch prints)
CSI_NOT_SGR = re.compile(r"\x1b\[[0-9;?]*[A-LN-Za-ln-z]")

def info_lines(config_path):
    if not shutil.which("fastfetch"):
        return ["fastfetch is not installed"]
    r = subprocess.run(["fastfetch", "--config", str(config_path), "--logo-type", "none", "--pipe", "false"],
                       capture_output=True, text=True, timeout=30)
    return CSI_NOT_SGR.sub("", r.stdout).rstrip("\n").split("\n")

def compose(anim, frame, info):
    top, left, right = anim["pad"]
    W, H = anim["width"], anim["height"]
    total = max(len(info), top + H)
    out = []
    for i in range(total):
        li = i - top
        logo = frame[li] if 0 <= li < H else " " * W
        lead = (" " * left + logo + " " * right) if W else ""
        out.append(lead + (info[i] if i < len(info) else ""))
    return out
