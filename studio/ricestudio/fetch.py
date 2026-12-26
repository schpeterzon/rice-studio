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

def load_settings():
    s = default_settings()
    if SETTINGS.exists():
        try:
            saved = json.loads(SETTINGS.read_text())
            s["logo"].update(saved.get("logo", {}))
            s["info"].update(saved.get("info", {}))
            s["start"] = saved.get("start", "anim")
            if saved.get("modules"):
                known = {m["id"] for m in saved["modules"]}
                s["modules"] = [m for m in saved["modules"] if m["id"] in MOD] + [m for m in s["modules"] if m["id"] not in known]
        except (ValueError, OSError):
            pass
    return s

def save_settings(s):
    FDATA.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=2, ensure_ascii=False))


# ------------------------------------------------------------ logo
def logo_grid(L, frame=None):
    src = L["source"]
    if src == "none":
        return None
    if src == "distro":
        g = aa.distro_logo(small=int(L.get("rows", 10)) < 9)
        return g if L["gradient"] == "original" else aa.colorize(g, L["colors"], L["gradient"])
    rows = int(L.get("rows", 10))
    if src == "text":
        px = aa.pixels_from_text(L.get("text") or "RICE", rows, L.get("font") or "sans:bold")
    elif src == "image":
        if not L.get("image") or not Path(L["image"]).exists():
            raise RuntimeError("Choose a picture for the logo")
        px = aa.pixels_from_image(L["image"], rows, frame)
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
    if eff == "gif" and L["source"] == "image" and aa.image_frame_count(L["image"]) > 1:
        n = min(48, aa.image_frame_count(L["image"]))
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

def apply(s, log=print):
    if not shutil.which("fastfetch"):
        log("Note: fastfetch is not installed yet (it comes with ./setup.sh --shell)")
    FF_DIR.mkdir(parents=True, exist_ok=True)
    BACKUPS.mkdir(parents=True, exist_ok=True)
    if FF_CONF.exists():
        txt = FF_CONF.read_text(errors="replace")
        if not txt.startswith("// Made by Rice Studio") and not ORIGINAL.exists():
            shutil.copy2(FF_CONF, ORIGINAL)
            log(f"Your previous fastfetch config is saved as {ORIGINAL.name}")
        shutil.copy2(FF_CONF, BACKUPS / time.strftime("config-%Y%m%d-%H%M%S.jsonc"))
        for old in sorted(BACKUPS.glob("config-*.jsonc"))[:-20]:
            old.unlink()
    logo = build_logo(s["logo"])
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
