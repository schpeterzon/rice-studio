"""Rice Studio backend: presets, snapshots, applying looks to KDE Plasma + kitty + zsh/starship.

A preset is a folder:  presets/<id>/preset.json  (+ layout/ with panel & widget files, cli/ with raw configs,
preview.png).  A restore point is the same thing, stored under backups/, so restoring = applying it.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, uuid
from datetime import datetime
from pathlib import Path

from . import palettes, rawconf

HOME = Path.home()
CFG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / "rice-studio"
STATE = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state")) / "rice-studio"
PRESETS, BACKUPS, WALLS, THUMBS = DATA / "presets", STATE / "backups", DATA / "wallpapers", DATA / "thumbs"
RES = Path(__file__).resolve().parent.parent / "data"
APPLETSRC = CFG / "plasma-org.kde.plasma.desktop-appletsrc"
PLASMASHELLRC = CFG / "plasmashellrc"
KWINRC = CFG / "kwinrc"
BREW = Path("/home/linuxbrew/.linuxbrew")
BREW_ZSH = BREW / "bin/zsh"


# ---------------------------------------------------------------- distro detection
def os_release():
    d = {}
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                d[k] = v.strip().strip('"')
    except OSError:
        pass
    return d

def distro_family():
    """'arch' (Arch, CachyOS, EndeavourOS, Manjaro…), 'fedora' (Fedora, Bazzite…), 'debian', 'suse' or 'other'."""
    r = os_release()
    ids = {r.get("ID", "")} | set(r.get("ID_LIKE", "").split())
    for fam in ("arch", "fedora", "debian", "suse"):
        if fam in ids or (fam == "debian" and "ubuntu" in ids) or (fam == "suse" and any("suse" in i for i in ids)):
            return fam
    return "other"

def find_zsh():
    """System zsh first (pacman/dnf/apt), then Homebrew."""
    for c in ("/usr/bin/zsh", "/bin/zsh", shutil.which("zsh"), str(BREW_ZSH)):
        if c and Path(c).exists():
            return Path(c)
    return None

def install_hint(kind="zsh"):
    pkgs = {"zsh": {"arch": "sudo pacman -S --needed zsh zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search",
                    "fedora": "brew install zsh zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search",
                    "debian": "sudo apt install zsh zsh-autosuggestions zsh-syntax-highlighting"}}
    return pkgs[kind].get(distro_family(), pkgs[kind]["fedora"]) + "   (or run ./setup.sh --shell)"

def _find_qdbus():
    for c in ("qdbus-qt6", "qdbus6", "/usr/lib/qt6/bin/qdbus", "/usr/lib64/qt6/bin/qdbus", "qdbus"):
        w = shutil.which(c) if not c.startswith("/") else (c if Path(c).exists() else None)
        if w:
            return w
    return "qdbus-qt6"

QDBUS = _find_qdbus()
MAX_BACKUPS = 25

PARTS = {  # id -> (label, description)
    "wallpaper": ("Wallpapers and lock screen", "Per-screen wallpaper and the lock screen image"),
    "theme": ("Colours, icons and style", "Colour scheme, accent, Plasma style, icons, cursor, window borders"),
    "system": ("Fonts, sounds and the rest", "Splash screen, app style, effects, Konsole, file manager, and programs a look keeps running"),
    "layout": ("Panels, widgets and desktop icons", "Restarts the Plasma shell for a moment"),
    "terminal": ("Terminal (kitty)", "Colours, font, transparency"),
    "shell": ("Shell and prompt", "zsh setup and the starship prompt"),
    "fetch": ("Fetch", "fastfetch logo, animation and info lines"),
}

for d in (PRESETS, BACKUPS, THUMBS):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- shell helpers
def run(cmd, timeout=40, check=False, input=None, cwd=None):
    env = None
    if cmd and str(cmd[0]).startswith("plasma-apply-") and not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=input, env=env, cwd=cwd)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        if check:
            raise RuntimeError(f"{cmd[0]}: {e}")
        return subprocess.CompletedProcess(cmd, 127, "", str(e))
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:2])} failed: {(r.stderr or r.stdout).strip()}")
    return r

def plasma_js(script, timeout=20):
    r = run([QDBUS, "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", script], timeout)
    if r.returncode != 0:
        raise RuntimeError("Plasma shell did not answer: " + (r.stderr or r.stdout).strip()[:200])
    return r.stdout

def kread(file, groups, key, default=""):
    cmd = ["kreadconfig6", "--file", file]
    for g in groups:
        cmd += ["--group", g]
    r = run(cmd + ["--key", key])
    v = r.stdout.strip()
    return v if v else default

def kwrite(file, groups, key, value):
    cmd = ["kwriteconfig6", "--file", file]
    for g in groups:
        cmd += ["--group", g]
    if value is None:
        cmd += ["--key", key, "--delete"]
    else:
        cmd += ["--key", key, str(value)]
    run(cmd, check=True)


# ---------------------------------------------------------------- screens
def screens():
    """Live screens from Plasma, cached so previews work when the shell is restarting."""
    cache = STATE / "screens.json"
    try:
        out = plasma_js('var o=[];for(var i=0;i<screenCount;i++){var g=screenGeometry(i);'
                        'o.push({i:i,x:g.x,y:g.y,w:g.width,h:g.height});}print(JSON.stringify(o));')
        s = json.loads(out.strip())
        if s:
            cache.write_text(json.dumps(s))
            return s
    except Exception:
        pass
    if cache.exists():
        return json.loads(cache.read_text())
    return [{"i": 0, "x": 0, "y": 0, "w": 2560, "h": 1440}, {"i": 1, "x": 2560, "y": 0, "w": 3440, "h": 1440}]

def screen_label(s):
    wide = s["w"] / s["h"] > 2
    return f"Screen {s['i'] + 1} · {'ultrawide' if wide else '16:9'} ({s['w']}×{s['h']})"


# ---------------------------------------------------------------- wallpaper library
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")

def wallpaper_library():
    """Returns list of {id, name, group, std, wide, lock} – std/wide are file paths."""
    items = []
    if WALLS.exists():
        for gdir in sorted(p for p in WALLS.iterdir() if p.is_dir()):
            files = {f.name: f for f in gdir.iterdir() if f.suffix.lower() in IMG_EXT}
            if "desktop-4k.png" in files:  # a full theme folder
                items.append({"id": gdir.name, "name": gdir.name.replace("neutral-", "").title(), "group": "Rice themes",
                              "std": str(files["desktop-4k.png"]), "wide": str(files.get("desktop-ultrawide.png", files["desktop-4k.png"])),
                              "lock": str(files.get("lockscreen.png", files["desktop-4k.png"]))})
                continue
            names = sorted({re.sub(r"-(4k|ultrawide)$", "", f.stem) for f in files.values()})
            for n in names:
                std = next((f for f in files.values() if f.stem == n + "-4k"), None)
                wide = next((f for f in files.values() if f.stem == n + "-ultrawide"), None)
                one = std or wide or next((f for f in files.values() if f.stem == n), None)
                if not one:
                    continue
                items.append({"id": f"{gdir.name}/{n}", "name": n.replace("-", " ").title(), "group": gdir.name.title(),
                              "std": str(std or one), "wide": str(wide or one), "lock": str(std or one)})
    pics = HOME / "Pictures/Wallpapers"
    if pics.exists():
        for f in sorted(pics.iterdir()):
            if f.suffix.lower() in IMG_EXT:
                items.append({"id": "file:" + str(f), "name": f.stem[:28], "group": "Your pictures",
                              "std": str(f), "wide": str(f), "lock": str(f)})
    seen = {i["std"] for i in items}
    for it in system_wallpapers():
        if it["std"] not in seen:
            seen.add(it["std"])
            items.append(it)
    return items

def _wallpaper_package(d):
    """A Plasma wallpaper package (metadata + contents/images/WxH.ext): its name and largest image."""
    imgs = [f for f in (d / "contents/images").glob("*") if f.suffix.lower() in IMG_EXT]
    if not imgs:
        return None, None
    def area(f):
        m = re.match(r"(\d+)x(\d+)", f.stem)
        return int(m[1]) * int(m[2]) if m else 0
    name = d.name
    try:
        name = json.loads((d / "metadata.json").read_text())["KPlugin"]["Name"]
    except (OSError, ValueError, KeyError, TypeError):
        for line in (d / "metadata.desktop").read_text(errors="ignore").splitlines() if (d / "metadata.desktop").exists() else []:
            if line.startswith("Name="):
                name = line[5:].strip()
                break
    return name, max(imgs, key=area)

_SYS_WALLS = [0.0, []]

def system_wallpapers():
    if time.time() - _SYS_WALLS[0] > 20:
        _SYS_WALLS[:] = [time.time(), _scan_system_wallpapers()]
    return _SYS_WALLS[1]

def _scan_system_wallpapers():
    """What System Settings → Wallpaper lists: Plasma's wallpaper folders (packages and plain pictures,
    searched recursively) and the pictures or folders added there with "Add…"."""
    roots = [HOME / ".local/share/wallpapers"]
    for d in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":"):
        if d and Path(d, "wallpapers") not in roots:
            roots.append(Path(d, "wallpapers"))
    extra = kread("plasmarc", ["Wallpapers"], "usersWallpapers", "")
    roots += [Path(p.removeprefix("file://")) for p in extra.split(",") if p.strip()]
    items, done = [], set()

    def add(path, name, group):
        if str(path) in done:
            return
        done.add(str(path))
        items.append({"id": "file:" + str(path), "name": name[:28], "group": group,
                      "std": str(path), "wide": str(path), "lock": str(path)})

    for root in roots:
        try:
            if root.is_file():
                if root.suffix.lower() in IMG_EXT:
                    add(root, root.stem, "Added in System Settings")
                continue
            if not root.is_dir():
                continue
            for d in sorted(root.iterdir(), key=lambda p: p.name.lower()):
                if d.is_dir() and (d / "contents/images").is_dir():
                    name, img = _wallpaper_package(d)
                    if img:
                        add(img, name, "System wallpapers")
                elif d.is_dir():
                    for f in sorted(d.rglob("*"), key=lambda p: str(p).lower()):
                        if f.suffix.lower() in IMG_EXT and "contents" not in f.relative_to(d).parts[:-1]:
                            add(f, f.stem.replace("_", " "), d.name.replace("-", " ").replace("_", " ").title())
                elif d.suffix.lower() in IMG_EXT:
                    add(d, d.stem.replace("_", " "), "System wallpapers")
        except OSError:
            continue
    return items

def locate(path, preset_dir=None):
    """A file a preset points at, found again on another computer or after a reinstall: the same path,
    the same file in Rice Studio's own data, the same place in this home folder, or the preset's copy."""
    if not path:
        return None
    p = Path(path)
    if p.exists():
        return p
    s, tries = str(p), []
    if "/rice-studio/" in s:
        tries.append(DATA / s.split("/rice-studio/", 1)[1])
    m = re.match(r"^(?:/var)?/home/[^/]+/(.+)$", s)
    if m:
        tries.append(HOME / m[1])
    if preset_dir:
        tries.append(Path(preset_dir) / "assets/walls" / p.name)
    return next((t for t in tries if t.exists()), None)

def resolve_wallpaper(choice, screen=None, lock=False, preset_dir=None):
    """choice = library id or 'file:/path'. Picks the ultrawide variant for wide screens."""
    if not choice or choice.startswith("plugin:"):
        return None
    if choice.startswith("live:"):   # live ASCII wallpaper: a converted picture has a thumbnail
        try:
            anim = json.loads(choice[5:]).get("Anim")
        except ValueError:
            return None
        t = locate(Path(anim).parent / "thumb.png", None) if anim else None
        if not t and anim and preset_dir:
            t = locate(Path(preset_dir) / "assets/live" / Path(anim).parent.name / "thumb.png")
        return str(t) if t else None
    lib = {i["id"]: i for i in wallpaper_library()}
    if choice in lib:
        it = lib[choice]
        if lock:
            return it["lock"]
        return it["wide"] if screen and screen["w"] / screen["h"] > 2 else it["std"]
    if choice.startswith("file:"):
        f = locate(choice[5:], preset_dir)
        return str(f) if f else choice[5:]
    return choice if os.path.isabs(choice) else None

def thumbnail(path, width=480):
    """Cached PNG thumbnail path (PNG so cairo can read it directly)."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    p = Path(path)
    if not p.exists():
        return None
    key = hashlib.sha1(f"{p}:{p.stat().st_mtime}:{width}".encode()).hexdigest()[:20]
    t = THUMBS / f"{key}.png"
    if not t.exists():
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(p), width, -1, True)
        pb.savev(str(t), "png", [], [])
    return str(t)


# ---------------------------------------------------------------- theme discovery
def _dirs(*paths):
    return [Path(p).expanduser() for p in paths]

def color_schemes():
    out = {}
    for d in _dirs("/usr/share/color-schemes", "~/.local/share/color-schemes"):
        for f in sorted(d.glob("*.colors")) if d.exists() else []:
            name = f.stem
            for line in f.read_text(errors="ignore").splitlines():
                if line.startswith("Name="):
                    name = line[5:].strip()
                    break
            out[f.stem] = {"name": name, "path": str(f)}
    return out

def scheme_colors(scheme_id):
    """Window/view/accent colours of a scheme, for drawing previews."""
    info = color_schemes().get(scheme_id or "")
    res = {"window": "#2a2e36", "window_fg": "#e6e6e6", "view": "#1f2228", "accent": "#3daee9", "header": "#2a2e36"}
    if not info:
        return res
    group, vals = None, {}
    for line in Path(info["path"]).read_text(errors="ignore").splitlines():
        if line.startswith("["):
            group = line.strip("[]")
        elif "=" in line and group:
            k, v = line.split("=", 1)
            vals[(group, k.strip())] = v.strip()
    def rgb(g, k):
        v = vals.get((g, k))
        if not v:
            return None
        try:
            r, gg, b = [int(x) for x in v.split(",")[:3]]
            return f"#{r:02x}{gg:02x}{b:02x}"
        except ValueError:
            return None
    res["window"] = rgb("Colors:Window", "BackgroundNormal") or res["window"]
    res["window_fg"] = rgb("Colors:Window", "ForegroundNormal") or res["window_fg"]
    res["view"] = rgb("Colors:View", "BackgroundNormal") or res["view"]
    res["accent"] = rgb("Colors:Selection", "BackgroundNormal") or res["accent"]
    res["header"] = rgb("Colors:Header", "BackgroundNormal") or res["window"]
    return res

def icon_themes():
    out = []
    for d in _dirs("/usr/share/icons", "~/.local/share/icons", "~/.icons"):
        if not d.exists():
            continue
        for t in sorted(d.iterdir()):
            if (t / "index.theme").exists() and not (t / "cursors").exists() and t.name not in ("hicolor", "default", "locolor"):
                out.append(t.name)
    return sorted(set(out), key=str.lower)

def cursor_themes():
    out = []
    for d in _dirs("/usr/share/icons", "~/.local/share/icons", "~/.icons"):
        if d.exists():
            out += [t.name for t in d.iterdir() if (t / "cursors").is_dir() and t.name != "default"]
    return sorted(set(out), key=str.lower)

def plasma_styles():
    out = []
    for d in _dirs("/usr/share/plasma/desktoptheme", "~/.local/share/plasma/desktoptheme"):
        if d.exists():
            out += [t.name for t in d.iterdir() if t.is_dir()]
    return sorted(set(out), key=str.lower)

def decorations():
    """(library, theme) pairs: Breeze plus installed Aurorae themes."""
    out = [("org.kde.breeze", "Breeze", "Breeze")]
    for d in _dirs("/usr/share/aurorae/themes", "~/.local/share/aurorae/themes"):
        if d.exists():
            for t in sorted(d.iterdir()):
                if t.is_dir():
                    out.append(("org.kde.kwin.aurorae", "__aurorae__svg__" + t.name, t.name))
    return out

def global_themes():
    """Installed global themes: {id: {name, path, has_layout, preview}}."""
    out = {}
    for d in _dirs("/usr/share/plasma/look-and-feel", "~/.local/share/plasma/look-and-feel"):
        if not d.exists():
            continue
        for p in sorted(d.iterdir()):
            if not (p / "contents").is_dir():
                continue
            name = p.name
            try:
                meta = json.loads((p / "metadata.json").read_text())
                name = meta.get("KPlugin", {}).get("Name") or name
            except Exception:
                pass
            lay = p / "contents/layouts/org.kde.plasma.desktop-layout.js"
            prev = p / "contents/previews/preview.png"
            out[p.name] = {"name": name, "path": str(p), "has_layout": lay.exists(),
                           "preview": str(prev) if prev.exists() else None}
    return out

def global_theme_defaults(theme_id):
    """Parts a global theme sets (only ones installed here), mapped to preset fields."""
    info = global_themes().get(theme_id or "")
    if not info:
        return {}
    f = Path(info["path"]) / "contents/defaults"
    if not f.exists():
        return {}
    g = parse_ini(f.read_text(errors="ignore"))
    val = lambda *k: g.get(tuple(k[:-1]), {}).get(k[-1])
    out = {}
    cs = val("kdeglobals", "General", "ColorScheme")
    if cs and cs in color_schemes():
        out["colorscheme"] = cs
    ic = val("kdeglobals", "Icons", "Theme")
    if ic and ic in icon_themes():
        out["icons"] = ic
    cu = val("kcminputrc", "Mouse", "cursorTheme")
    if cu and cu in cursor_themes():
        out["cursor"] = cu
    ps = val("plasmarc", "Theme", "name")
    if ps and ps in plasma_styles():
        out["plasma_style"] = ps
    lib, th = val("kwinrc", "org.kde.kdecoration2", "library"), val("kwinrc", "org.kde.kdecoration2", "theme")
    if lib:
        out["decoration"] = [lib, th or ""]
    return out

def parse_lnf_layout(theme_id, screen_list=None):
    """Rough reading of a global theme's layout script, enough to draw its panels in the preview."""
    info = global_themes().get(theme_id or "")
    if not info or not info["has_layout"]:
        return None
    js = (Path(info["path"]) / "contents/layouts/org.kde.plasma.desktop-layout.js").read_text(errors="ignore")
    # loadTemplate("x") pulls in a shared layout (Breeze uses the default bottom panel this way)
    for name in re.findall(r"loadTemplate\(\s*[\"']([^\"']+)", js):
        for d in _dirs("/usr/share/plasma/layout-templates", "~/.local/share/plasma/layout-templates"):
            t = d / name / "contents/layout.js"
            if t.exists():
                js = t.read_text(errors="ignore") + "\n" + js
                break
    js = re.sub(r"//[^\n]*", "", js)   # ignore commented-out widgets
    panels, order = {}, []
    for m in re.finditer(r"(?:var|let|const)?\s*(\w+)\s*=\s*new\s+Panel\b", js):
        panels[m.group(1)] = {"id": m.group(1), "screen": 0, "location": "bottom", "thickness": 44, "floating": False,
                              "fit": False, "widgets": []}
        order.append(m.group(1))
    for m in re.finditer(r"(\w+)\.(location|height|lengthMode|floating)\s*=\s*([^;\n]+)", js):
        p = panels.get(m.group(1))
        if not p:
            continue
        key, v = m.group(2), m.group(3).strip().strip("\"'")
        if key == "location":
            p["location"] = v
        elif key == "height":
            num = re.match(r"^\d+$", v)
            p["thickness"] = int(v) if num else 36
        elif key == "lengthMode":
            p["fit"] = v == "fit"
        elif key == "floating":
            p["floating"] = v in ("true", "1")
    for p in panels.values():   # the default panel is floating unless the script says otherwise
        p["floating"] = p["floating"] or "floating" not in js
    for m in re.finditer(r"(\w+)\.addWidget\(\s*[\"']([^\"']+)[\"']", js):
        p = panels.get(m.group(1))
        if p:
            p["widgets"].append({"plugin": m.group(2), "name": nice_name(m.group(2))})
    if not panels:
        return None
    return {"panels": [panels[k] for k in order], "desktops": [], "from_global_theme": True}

def monospace_fonts():
    try:
        import gi
        gi.require_version("PangoCairo", "1.0")
        from gi.repository import PangoCairo
        fams = PangoCairo.FontMap.get_default().list_families()
        names = sorted({f.get_name() for f in fams if f.is_monospace()} - {"Noto Color Emoji", "Twemoji", "Symbols Nerd Font Mono", "Monospace"})
        return names or ["Fira Code"]
    except Exception:
        return ["Fira Code", "Hack", "Adwaita Mono", "Liberation Mono"]


# ---------------------------------------------------------------- reading the live desktop
def current_theme_state():
    h = kread("kdeglobals", ["General"], "ColorSchemeHash")
    scheme = kread("kdeglobals", ["General"], "ColorScheme")
    if not scheme and h:
        for sid, info in color_schemes().items():
            if hashlib.sha1(Path(info["path"]).read_bytes()).hexdigest() == h:
                scheme = sid
                break
    accent = kread("kdeglobals", ["General"], "AccentColor")
    if accent and "," in accent:
        r, g, b = [int(x) for x in accent.split(",")[:3]]
        accent = f"#{r:02x}{g:02x}{b:02x}"
    return {
        "colorscheme": scheme or "BreezeLight",
        "accent": accent or None,
        "icons": kread("kdeglobals", ["Icons"], "Theme", "breeze"),
        "plasma_style": kread("plasmarc", ["Theme"], "name", "default"),
        "cursor": kread("kcminputrc", ["Mouse"], "cursorTheme", "breeze_cursors"),
        "decoration": [kread("kwinrc", ["org.kde.kdecoration2"], "library", "org.kde.breeze"),
                       kread("kwinrc", ["org.kde.kdecoration2"], "theme", "Breeze")],
    }

def theme_of(desktop):
    """Only the theme values from a preset's desktop settings."""
    return {k: desktop.get(k) for k in ("colorscheme", "accent", "icons", "plasma_style", "cursor", "decoration")}

def _plugin_wallpaper(plugin, containment):
    """A wallpaper of another type (plain colour, slideshow, one from the store) with its settings."""
    head = f"[Containments][{containment}][Wallpaper][{plugin}]["
    config = {g[len(head):-1]: {k: rawconf.value(v) for k, v in keys.items()}
              for g, keys in rawconf.read(APPLETSRC).items() if g.startswith(head)}
    return "plugin:" + json.dumps({"plugin": plugin, "config": config}, sort_keys=True)

def current_wallpapers():
    """{screen_index: image path, or "live:…" or "plugin:…" for other types} for the current activity."""
    out = {}
    try:
        txt = plasma_js('var o={};for(const d of desktops()){d.currentConfigGroup=["Wallpaper","org.kde.image","General"];'
                        'var im=d.wallpaperPlugin=="org.kde.image"?String(d.readConfig("Image")||""):"";'
                        'if((im||d.wallpaperPlugin!="org.kde.image")&&!(d.screen in o))o[d.screen]=[d.wallpaperPlugin,d.id,im];}'
                        'print(JSON.stringify(o));')
        for k, (plugin, containment, image) in json.loads(txt.strip()).items():
            if image or plugin:
                out[int(k)] = image.replace("file://", "") if image else _plugin_wallpaper(plugin, containment)
    except Exception:
        pass
    try:   # screens showing a live ASCII wallpaper are recorded as such, so restore points bring it back
        from . import live
        for i, e in live.current().items():
            if e.get("plugin") == live.PLUGIN_ID:
                out[i] = live.choice_for({k: e[k] for k in ("Mode", "Scene", "Anim", "Video") if e.get(k)})
    except Exception:
        pass
    return out

def plugin_name(kind, plugin, preset_dir=None):
    """What the author calls a widget, a wallpaper type or a global theme. It may only be there as a file saved in a preset."""
    for base in [USER_SHARE] + SYS_SHARE + ([Path(preset_dir) / "assets/share"] if preset_dir else []):
        try:
            return json.loads((base / "plasma" / kind / plugin / "metadata.json").read_text())["KPlugin"]["Name"]
        except (OSError, ValueError, KeyError):
            pass
    return plugin

def wallpaper_name(choice, preset_dir=None):
    """What to call a wallpaper choice."""
    if not choice:
        return "None"
    if choice.startswith("live:"):
        c = json.loads(choice[len("live:"):])
        what = c.get("Scene") if c.get("Mode") == "scene" else Path(c.get("Anim") or "").parent.name or Path(c.get("Video") or "video").name
        return f"Live ASCII · {what}"
    if choice.startswith("plugin:"):
        return plugin_name("wallpapers", json.loads(choice[len("plugin:"):])["plugin"], preset_dir)
    items, f = wallpaper_library(), Path(choice.replace("file:", ""))
    # the file of a wallpaper in the library: a restore point knows it by that
    same = {i["name"] for i in items if str(f) in (i["std"], i["wide"])} or {i["name"] for i in items if f.name in (Path(i["std"]).name, Path(i["wide"]).name)}
    return {i["id"]: i["name"] for i in items}.get(choice) or (same.pop() if len(same) == 1 else f.name)

def _lock_type():
    return kread("kscreenlockerrc", ["Greeter"], "WallpaperPlugin", "org.kde.image")

def current_lockscreen():
    if _lock_type() != "org.kde.image":
        return None
    v = kread("kscreenlockerrc", ["Greeter", "Wallpaper", "org.kde.image", "General"], "Image")
    return v.replace("file://", "") if v else None


# ---------------------------------------------------------------- panel / widget layout parsing
def parse_ini(text):
    groups, cur = {}, None
    for line in text.splitlines():
        if line.startswith("[") and line.rstrip().endswith("]"):
            cur = tuple(re.findall(r"\[([^\]]*)\]", line))
            groups.setdefault(cur, {})
        elif "=" in line and cur is not None:
            k, v = line.split("=", 1)
            groups[cur][k] = v
    return groups

LOC = {"3": "top", "4": "bottom", "5": "left", "6": "right"}
NICE = {
    "org.kde.plasma.kickoff": "App menu", "org.kde.plasma.kicker": "App menu", "org.kde.plasma.kickerdash": "App dashboard",
    "org.kde.plasma.pager": "Desktop switcher", "org.kde.plasma.icontasks": "Taskbar (icons)",
    "org.kde.plasma.taskmanager": "Taskbar", "org.kde.plasma.systemtray": "System tray",
    "org.kde.plasma.digitalclock": "Clock", "org.kde.plasma.showdesktop": "Show desktop",
    "org.kde.plasma.marginsseparator": "Spacer", "org.kde.plasma.panelspacer": "Spacer",
    "org.kde.plasma.systemmonitor": "System monitor", "org.kde.plasma.systemmonitor.cpu": "CPU monitor",
    "org.kde.plasma.systemmonitor.memory": "Memory monitor", "org.kde.plasma.weather": "Weather",
    "org.kde.plasma.mediacontroller": "Media player", "luisbocanegra.audio.visualizer": "Audio visualizer",
    "Solid.Square.Music": "Music widget", "org.kde.plasma.notes": "Notes", "org.kde.plasma.analogclock": "Analog clock",
    "org.kde.plasma.folder": "Desktop", "org.kde.plasma.appmenu": "Global menu", "org.kde.plasma.kimpanel": "Input method", "org.kde.plasma.windowlist": "Window list", "org.kde.plasma.trash": "Trash",
}

def nice_name(plugin):
    if plugin in NICE:
        return NICE[plugin]
    tail = plugin.split(".")[-1]
    return re.sub(r"(?<!^)(?=[A-Z])", " ", tail).replace("-", " ").replace("_", " ").title()

def is_desktop(location, plugin):
    """Is this containment a desktop? The others are panels and the inside of the system tray."""
    return location in ("0", "", None) and bool(plugin) and plugin != "org.kde.panel" and "systemtray" not in plugin

def parse_layout(appletsrc_text, shellrc_text="", screen_list=None):
    """Summary used by the UI and preview: panels (with widget order) and desktop widgets with geometry. "own" is the
    plugin of a desktop that isn't KDE's: it paints everything itself, the wallpaper too."""
    g = parse_ini(appletsrc_text)
    sh = parse_ini(shellrc_text)
    scr = {s["i"]: s for s in (screen_list or [])}
    panels, desks = [], []
    for key, vals in g.items():
        if len(key) != 2 or key[0] != "Containments":
            continue
        cid, plugin = key[1], vals.get("plugin", "")
        applets = {k[3]: v.get("plugin", "") for k, v in g.items()
                   if len(k) == 4 and k[0] == "Containments" and k[1] == cid and k[2] == "Applets"}
        screen = int(vals.get("lastScreen", "0") or 0)
        if plugin == "org.kde.panel":
            order = g.get(("Containments", cid, "General"), {}).get("AppletOrder", "")
            ids = [i for i in order.split(";") if i in applets] or sorted(applets, key=int)
            ids += [i for i in sorted(applets, key=int) if i not in ids]
            view = sh.get(("PlasmaViews", f"Panel {cid}"), {})
            thick = sh.get(("PlasmaViews", f"Panel {cid}", "Defaults"), {}).get("thickness", "44")
            panels.append({"id": cid, "screen": screen, "location": LOC.get(vals.get("location", "4"), "bottom"),
                           "thickness": int(float(thick)), "floating": view.get("floating", "1") == "1",
                           "widgets": [{"plugin": applets[i], "name": nice_name(applets[i])} for i in ids]})
        elif is_desktop(vals.get("location"), plugin):
            s = scr.get(screen)
            geo = vals.get(f"ItemGeometries-{s['w']}x{s['h']}") if s else None
            geo = geo or vals.get("ItemGeometriesHorizontal", "")
            pos = {}
            for m in re.finditer(r"Applet-(\d+):([\d.]+),([\d.]+),([\d.]+),([\d.]+)", geo):
                pos[m.group(1)] = [float(m.group(j)) for j in range(2, 6)]
            ws = [{"plugin": p, "name": nice_name(p), "geo": pos.get(i)} for i, p in sorted(applets.items(), key=lambda x: int(x[0]))]
            desks.append({"id": cid, "screen": screen, "activity": vals.get("activityId", ""), "widgets": ws,
                          "own": None if plugin.startswith("org.kde.") else plugin})
    # Keep one desktop per screen (the one with the most widgets – other activities are rarely used)
    best = {}
    if scr:  # ignore leftovers from monitors that are no longer connected
        desks = [d for d in desks if d["screen"] in scr]
        panels = [p for p in panels if p["screen"] in scr]
    for d in desks:
        if d["screen"] not in best or len(d["widgets"]) > len(best[d["screen"]]["widgets"]):
            best[d["screen"]] = d
    return {"panels": sorted(panels, key=lambda p: p["screen"]), "desktops": [best[k] for k in sorted(best)]}

def desktop_dir():
    r = run(["xdg-user-dir", "DESKTOP"])
    p = Path(r.stdout.strip() or HOME / "Desktop")
    return p if p.exists() else HOME / "Desktop"


# ---------------------------------------------------------------- presets
def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "preset"
    return f"{s}-{uuid.uuid4().hex[:6]}"

def default_preset(name="New preset"):
    pal = palettes.palette_copy("night")
    return {
        "version": 1, "name": name, "description": "", "created": datetime.now().isoformat(timespec="seconds"),
        "desktop": {"wallpaper": {"all": "night", "screens": {}}, "lockscreen": "night",
                    "colorscheme": "BreezeDark", "accent": pal["accent"], "icons": None, "plasma_style": "default",
                    "cursor": None, "decoration": ["org.kde.breeze", "Breeze"],
                    "global_theme": None, "global_layout": False},
        "terminal": {"mode": "generated", "colors": pal, "font": "Fira Code", "size": 12.5, "opacity": 0.92,
                     "blur": 24, "padding": 14, "cursor_trail": True, "tabs": "powerline",
                     "titlebar": False, "rounded": True, "radius": 12, "border": 0, "border_color": None},
        "shell": {"mode": "generated", "zsh": True, "prompt": "informative", "show_user": True, "os_icon": True},
        "layout": {"captured": False, "kwin": False},
    }

class Preset:
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads((self.path / "preset.json").read_text())

    id = property(lambda s: s.path.name)
    name = property(lambda s: s.data.get("name", s.path.name))
    is_backup = property(lambda s: s.path.parent == BACKUPS)

    def save(self):
        self.path.mkdir(parents=True, exist_ok=True)
        tmp = self.path / "preset.json.tmp"
        tmp.write_text(json.dumps(self.data, indent=2))
        tmp.replace(self.path / "preset.json")

    def layout_summary(self, screen_list=None):
        d = self.data.get("desktop", {})
        if d.get("global_theme") and d.get("global_layout"):
            lay = parse_lnf_layout(d["global_theme"], screen_list)
            if lay:
                return lay
        a = self.path / "layout" / APPLETSRC.name
        if not a.exists():
            return None
        s = self.path / "layout" / PLASMASHELLRC.name
        return parse_layout(a.read_text(errors="ignore"), s.read_text(errors="ignore") if s.exists() else "", screen_list)

    def desktop_icons(self):
        d = self.path / "layout" / "Desktop"
        return sorted(p.name for p in d.iterdir() if not p.name.startswith(".")) if d.exists() else []

    @property
    def preview(self):
        p = self.path / "preview.png"
        return p if p.exists() else None

def list_presets():
    out = []
    for p in PRESETS.iterdir():
        if (p / "preset.json").exists():
            try:
                out.append(Preset(p))
            except Exception:
                pass
    order = {"night": 0, "day": 1, "moss": 2, "slate": 3}
    return sorted(out, key=lambda p: (p.data.get("pinned_order", 50), order.get(p.data.get("builtin", ""), 9), p.name.lower()))

def list_backups():
    out = []
    for p in BACKUPS.iterdir():
        if (p / "preset.json").exists():
            try:
                out.append(Preset(p))
            except Exception:
                pass
    return sorted(out, key=lambda p: p.data.get("created", ""), reverse=True)

def find_preset(ref):
    ps = list_presets()
    for p in ps:
        if p.id == ref or p.name.lower() == ref.lower():
            return p
    for p in ps:
        if p.name.lower().startswith(ref.lower()):
            return p
    return None

def new_preset(data):
    p = Preset.__new__(Preset)
    p.path = PRESETS / slug(data["name"])
    p.data = data
    p.save()
    return p

def duplicate(preset, name=None):
    dest = PRESETS / slug(name or preset.name + " copy")
    shutil.copytree(preset.path, dest)
    p = Preset(dest)
    p.data["name"] = name or preset.name + " copy"
    p.data.pop("builtin", None)
    p.data.pop("pinned_order", None)
    p.data["created"] = datetime.now().isoformat(timespec="seconds")
    if preset.is_backup:
        from . import details, watch
        look = watch.Before.load(p.data.pop("look", None))
        for k in ("in_use", "keep", "seen"):
            p.data.pop(k, None)
        p.save()
        _make_movable(p, look)
    p.save()
    return p

def _make_movable(preset, look):
    """What named presets have and restore points don't need: the files of the look, so that it also comes back on
    another computer or after its themes were removed."""
    from . import details
    try:
        bundle_assets(preset)
    except OSError:
        pass
    if preset.data.get("system"):
        details.for_preset(preset, look)

def delete(preset):
    shutil.rmtree(preset.path)


# ---------------------------------------------------------------- capturing the current desktop
def capture_layout(dest):
    """Copy panels/widgets/desktop-icon files into dest/layout."""
    lay = Path(dest) / "layout"
    if lay.exists():
        shutil.rmtree(lay)
    lay.mkdir(parents=True)
    for f in (APPLETSRC, PLASMASHELLRC, KWINRC):
        if f.exists():
            shutil.copy2(f, lay / f.name)
    dd, out = desktop_dir(), lay / "Desktop"
    out.mkdir()
    if dd.exists():
        for f in dd.iterdir():  # launchers and small files only; big files are left where they are
            if f.is_file() and (f.suffix in (".desktop", "") or f.name == ".directory") and f.stat().st_size < 1_000_000:
                shutil.copy2(f, out / f.name)

def capture_cli(dest):
    cli = Path(dest) / "cli"
    if cli.exists():
        shutil.rmtree(cli)
    cli.mkdir(parents=True)
    k = CFG / "kitty"
    if k.exists():
        shutil.copytree(k, cli / "kitty", symlinks=False, ignore_dangling_symlinks=True)
    present = []
    for src, name in ((HOME / ".zshrc", "zshrc"), (CFG / "starship.toml", "starship.toml")):
        if src.exists():
            shutil.copy2(src, cli / name)
            present.append(name)
    (cli / "present.json").write_text(json.dumps(present))
    if "zshrc" in present:
        from . import shellrc, watch
        shellrc.note(cli, watch.before())

def capture_current(name, dest_root=PRESETS, description="", dest=None):
    """Snapshot everything as a preset: theme values, wallpapers, raw kitty/zsh/starship files, layout and the rest. With
    dest it goes to that folder in the format of a restore point."""
    from . import details, fetch, watch
    exact = dest is not None or dest_root == BACKUPS    # stays on this computer; named presets may move
    if not exact:
        watch.check(lambda m: None)     # is this the user's own desktop, or a look something else has set up?
    dest = Path(dest or Path(dest_root) / (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4] if exact else slug(name)))
    dest.mkdir(parents=True)
    walls = current_wallpapers()
    th = current_theme_state()
    first = next(iter(walls.values()), None)
    data = default_preset(name)
    data["description"] = description
    data["desktop"].update(th)
    choice = lambda v: v if v.startswith(("live:", "plugin:")) else "file:" + v
    data["desktop"]["wallpaper"] = {"all": choice(first) if first else None,
                                    "screens": {str(k): choice(v) for k, v in walls.items()}}
    lock = current_lockscreen()
    data["desktop"]["lockscreen"] = "file:" + lock if lock else None
    data["terminal"]["mode"] = "raw"
    data["terminal"]["move_opacity"] = moving_state()
    data["terminal"]["kwin_blur"] = blur_strength_state()
    data["terminal"]["wobbly"] = wobbly_state()
    if corners_plugin():
        data["terminal"]["rounded"], data["terminal"]["radius"] = corners_state()
    else:
        data["terminal"].pop("rounded", None)
    data["shell"]["mode"] = "raw"
    data["layout"] = {"captured": True, "kwin": True, "captured_at": datetime.now().isoformat(timespec="seconds")}
    data["screens"] = screens()
    p = Preset.__new__(Preset)
    p.path, p.data = dest, data
    p.save()
    capture_layout(dest)
    capture_cli(dest)
    data["fetch"] = fetch.capture(dest, exact=exact)
    data["start_hook"] = fetch.has_start_hook()
    data["system"] = details.capture(dest)
    if not exact:
        _make_movable(p, watch.before())
    p.save()
    if not exact:
        watch.saved(p)
    return p

def saved_text(preset):
    """What to say after saving a preset."""
    left = (preset.data.get("system") or {}).get("left_out")
    return f"Saved “{preset.name}”" + (f", but without {', '.join(left)}: too big, or it can't be read" if left else "")

def make_restore_point(reason):
    from . import watch
    p, look = capture_current("Restore point", BACKUPS, reason), watch.before()
    p.data.update(in_use=current_preset_id(), look=look and look.data)
    p.save()
    clean_restore_points()
    return p

def clean_restore_points():
    """Only keep the newest ones, and those that are the way back from a look."""
    from . import watch
    needed = watch.needed()
    for old in list_backups()[MAX_BACKUPS:]:
        if not old.data.get("keep") and old.id not in needed:
            shutil.rmtree(old.path, ignore_errors=True)


# ---------------------------------------------------------------- generating configs
def kitty_conf(t, use_zsh):
    c = t["colors"]
    acc = c.get("accent", c["color4"])
    lines = ["# kitty.conf - generated by Rice Studio. Edit the preset in the app instead of this file.", ""]
    zsh = find_zsh() if use_zsh else None
    if zsh:
        lines.append(f"shell                       {zsh} --login")
    lines += [
        f"font_family                 {t['font']}",
        "symbol_map                  U+E000-U+F8FF,U+F0000-U+FFFFF Symbols Nerd Font Mono",
        f"font_size                   {t['size']}",
        "modify_font                 cell_height 112%",
        "disable_ligatures           cursor",
        f"window_padding_width        {t['padding']}",
        f"hide_window_decorations     {'no' if t.get('titlebar') else 'yes'}",
        *kitty_shape_lines(t),
        f"background_opacity          {t['opacity']}",
        "dynamic_background_opacity  yes",          # lets a reload change the opacity of windows already open
        f"background_blur             {t['blur']}",
        "confirm_os_window_close     0",
        "enable_audio_bell           no",
        "cursor_shape                beam",
        f"cursor_trail                {3 if t.get('cursor_trail') else 0}",
        "scrollback_lines            20000",
        "copy_on_select              clipboard",
        "tab_bar_edge                top",
        f"tab_bar_style               {t.get('tabs', 'powerline')}",
        "tab_powerline_style         round",
        "enabled_layouts             splits,tall,stack",
        "map ctrl+shift+enter        launch --cwd=current --location=vsplit",
        "map ctrl+shift+minus        launch --cwd=current --location=hsplit",
        "allow_remote_control        socket-only",
        "listen_on                   unix:@kitty-{kitty_pid}",
        "", f"# colours: {c.get('name', 'custom')}",
        f"background                  {c['background']}",
        f"foreground                  {c['foreground']}",
        f"cursor                      {c.get('cursor', c['foreground'])}",
        f"selection_background        {c.get('selection_background', c['color8'])}",
        "selection_foreground        none",
        f"url_color                   {acc}",
        f"active_border_color         {t.get('border_color') or acc}",
        f"inactive_border_color       {c['color8']}",
        f"active_tab_background       {acc}",
        f"active_tab_foreground       {c['background']}",
        f"inactive_tab_background     {c['color0']}",
        f"inactive_tab_foreground     {c['color8']}",
        f"tab_bar_background          {c['background']}",
    ]
    lines += [f"color{i:<21} {c[f'color{i}']}" for i in range(16)]
    return "\n".join(lines) + "\n"

OS_GLYPHS = {"arch": "\uf303", "fedora": "\uf30a", "debian": "\uf306", "suse": "\uf314", "other": "\uf31a"}
DISTRO_GLYPHS = {"Bazzite": "\uf30a", "Fedora": "\uf30a", "Arch": "\uf303", "CachyOS": "\uf303", "EndeavourOS": "\uf322",
                 "Manjaro": "\uf312", "Garuda": "\uf337", "Ubuntu": "\uf31b", "Debian": "\uf306",
                 "openSUSE": "\uf314", "Linux": "\uf31a", "Unknown": "\uf31a"}
ICONS = {"os": OS_GLYPHS.get(distro_family(), "\uf31a"), "folder": "", "lock": "", "branch": "", "timer": "",
         "python": "", "node": "", "rust": "", "tux": ""}

def starship_toml(sh, colors):
    c = colors
    acc = c.get("accent", c["color4"])
    style = sh.get("prompt", "informative")
    mods = []
    if sh.get("os_icon", True) and style != "minimal":
        mods.append("$os")
    if sh.get("show_user", True) and style in ("informative", "two-line"):
        mods.append("$username")
    mods.append("$directory")
    mods += ["$git_branch", "$git_status"]
    if style in ("informative", "two-line"):
        mods += ["$python", "$nodejs", "$rust"]
    mods.append("$cmd_duration")
    fmt = "".join(mods) + ("$line_break" if style in ("two-line", "informative") else "") + "$character"
    char = {"minimal": "›", "lean": "❯", "informative": "❯", "two-line": "╰─❯"}.get(style, "❯")
    if style == "two-line":
        fmt = "[╭─](fg:muted)" + fmt
    os_sym = "".join(f'{k} = "{g} "\n' for k, g in DISTRO_GLYPHS.items())
    return f'''# starship.toml - generated by Rice Studio
palette = "studio"
add_newline = {"true" if style == "two-line" else "false"}
format = """{fmt}"""

[os]
disabled = false
style = "fg:accent"
[os.symbols]
{os_sym}
[username]
show_always = true
style_user = "fg:muted"
format = "[$user]($style) "

[directory]
style = "bold fg:accent2"
truncation_length = 3
truncate_to_repo = true
read_only = " {ICONS['lock']}"
format = "[{ICONS['folder']} $path]($style)[$read_only]($style) "

[git_branch]
symbol = "{ICONS['branch']} "
style = "fg:green"
format = "[$symbol$branch]($style) "

[git_status]
style = "fg:yellow"
format = "([$all_status$ahead_behind]($style) )"

[cmd_duration]
min_time = 2000
style = "fg:muted"
format = "[{ICONS['timer']} $duration]($style) "

[python]
format = "[{ICONS['python']} $version]($style) "
style = "fg:yellow"
[nodejs]
format = "[{ICONS['node']} $version]($style) "
style = "fg:green"
[rust]
format = "[{ICONS['rust']} $version]($style) "
style = "fg:red"

[character]
success_symbol = "[{char}](bold fg:accent)"
error_symbol = "[{char}](bold fg:red)"

[palettes.studio]
accent = "{acc}"
accent2 = "{c['color12']}"
muted = "{c['color8']}"
green = "{c['color2']}"
yellow = "{c['color3']}"
red = "{c['color1']}"
'''


# ---------------------------------------------------------------- applying
def _apply_scheme(name):
    r = run(["plasma-apply-colorscheme", name])
    if "already" in (r.stdout + r.stderr).lower():  # force a reload so a changed accent shows up
        alt = "BreezeClassic" if name != "BreezeClassic" else "BreezeDark"
        run(["plasma-apply-colorscheme", alt])
        r = run(["plasma-apply-colorscheme", name])
    if r.returncode not in (0, None):
        raise RuntimeError((r.stderr or r.stdout).strip())

def _wait_for_plasma(timeout=25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            plasma_js("print(1)", timeout=3)
            time.sleep(1.0)
            return True
        except Exception:
            time.sleep(0.6)
    return False

def apply_layout(preset, log, kwin=True):
    lay = preset.path / "layout"
    if not (lay / APPLETSRC.name).exists():
        log("No saved layout in this preset, panels left alone")
        return
    log("Restarting the Plasma shell to load the panels and widgets…")
    run(["systemctl", "--user", "stop", "plasma-plasmashell.service"], timeout=30)
    running = lambda: run(["pgrep", "-r", "R,S,D", "-u", str(os.getuid()), "-x", "plasmashell"]).returncode == 0
    if running():                    # started by hand, so systemd does not stop it
        run(["kquitapp6", "plasmashell"], timeout=15)
        t0 = time.time()
        while running() and time.time() - t0 < 8:
            time.sleep(0.2)
    try:
        time.sleep(0.8)
        shutil.copy2(lay / APPLETSRC.name, APPLETSRC)
        if (lay / PLASMASHELLRC.name).exists():
            shutil.copy2(lay / PLASMASHELLRC.name, PLASMASHELLRC)
        dd = desktop_dir()
        if (lay / "Desktop").exists():
            dd.mkdir(exist_ok=True)
            for f in (lay / "Desktop").iterdir():
                shutil.copy2(f, dd / f.name)
    finally:
        r = run(["systemctl", "--user", "start", "plasma-plasmashell.service"], timeout=30)
        if r.returncode != 0:
            subprocess.Popen(["setsid", "-f", "plasmashell"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not _wait_for_plasma():
        log("The Plasma shell is slow to come back; wallpapers may need a second apply")
    if kwin and preset.data.get("layout", {}).get("kwin") and (lay / KWINRC.name).exists():
        shutil.copy2(lay / KWINRC.name, KWINRC)
        run([QDBUS, "org.kde.KWin", "/KWin", "reconfigure"])
        log("Window manager settings restored")
    log("Panels, widgets and desktop icons restored")

def apply_wallpapers(d, log, preset_dir=None, undo=False):
    scr = screens()
    w = d.get("wallpaper", {})
    mapping, live_map, plugins = {}, {}, {}
    for s in scr:
        choice = w.get("screens", {}).get(str(s["i"])) or (None if undo and w.get("screens") else w.get("all"))
        if choice and choice.startswith("live:"):
            cfg = _live_media(json.loads(choice[5:]), preset_dir, log)
            if cfg:
                live_map[s["i"]] = cfg
            continue
        if choice and choice.startswith("plugin:"):
            plugins[s["i"]] = choice
            continue
        path = resolve_wallpaper(choice, s, preset_dir=preset_dir)
        if path and Path(path).exists():
            mapping[s["i"]] = path
        elif choice:
            log(f"Wallpaper for screen {s['i'] + 1} not found on this computer: {Path(choice.removeprefix('file:')).name}")
    if mapping:
        js = ("const m=" + json.dumps({str(k): "file://" + v for k, v in mapping.items()}) + ";"
              "for (const d of desktops()) { const p = m[String(d.screen)]; if (!p) continue;"
              " d.wallpaperPlugin='org.kde.image'; d.currentConfigGroup=['Wallpaper','org.kde.image','General'];"
              " d.writeConfig('Image', p);" + ("" if undo else " d.writeConfig('FillMode', 2);") + " }")
        plasma_js(js)
        log(f"Wallpaper set on {len(mapping)} screen(s)")
    if plugins:
        _plugin_wallpapers(plugins, log)
    if live_map:
        from . import live
        for i, cfg in live_map.items():
            full = live.config_for("scene", "eye")
            full.update(cfg)
            live.set_wallpaper(full, screen=i, log=log, restore_point=False)
    lock = resolve_wallpaper(d.get("lockscreen"), lock=True, preset_dir=preset_dir)
    grp = ["Greeter", "Wallpaper", "org.kde.image", "General"]
    if lock and Path(lock).exists():
        kwrite("kscreenlockerrc", grp, "Image", "file://" + lock)
        kwrite("kscreenlockerrc", grp, "PreviewImage", "file://" + lock)
        if _lock_type() != "org.kde.image":
            kwrite("kscreenlockerrc", ["Greeter"], "WallpaperPlugin", "org.kde.image")
        log("Lock screen image set")
    elif undo and not d.get("lockscreen") and current_lockscreen():   # it had never been changed back then
        kwrite("kscreenlockerrc", grp, "Image", None)
        kwrite("kscreenlockerrc", grp, "PreviewImage", None)
        log("Lock screen image back to Plasma's own")

def _plugin_wallpapers(choices, log):
    now, todo = current_wallpapers(), {}
    for i, choice in choices.items():
        w = json.loads(choice[len("plugin:"):])
        if not any((b / "plasma/wallpapers" / w["plugin"]).exists() for b in [USER_SHARE] + SYS_SHARE):
            log(f"Not installed: wallpaper type {w['plugin']}, screen {i + 1} keeps its wallpaper")
        elif now.get(i) != choice:
            todo[str(i)] = w
    if todo:
        plasma_js("const m=" + json.dumps(todo) + "; for (const d of desktops()) { const w = m[String(d.screen)]; if (!w) continue;"
                  " d.wallpaperPlugin = w.plugin; for (const g in w.config) { d.currentConfigGroup = ['Wallpaper', w.plugin].concat(g.split(']['));"
                  " for (const k in w.config[g]) d.writeConfig(k, w.config[g][k]); } d.reloadConfig(); }")
        log(f"Wallpaper set on {len(todo)} screen(s)")

# ---------------------------------------------------------------- presets that move between computers
USER_SHARE = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
SYS_SHARE = [Path(p) for p in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") if p]
THEME_PATHS = {"colorscheme": "color-schemes/{}.colors", "plasma_style": "plasma/desktoptheme/{}", "icons": "icons/{}",
               "cursor": "icons/{}", "aurorae": "aurorae/themes/{}", "global_theme": "plasma/look-and-feel/{}",
               "plasmoid": "plasma/plasmoids/{}"}
THEME_LABEL = {"colorscheme": "colour scheme", "plasma_style": "Plasma style", "icons": "icons", "cursor": "cursor",
               "aurorae": "window borders", "global_theme": "global theme", "plasmoid": "widget"}
# Themes Rice Studio can download when a preset needs them: (name pattern, kinds, repository). Their
# install.sh puts everything under ~/.local/share when it does not run as root.
THEME_SOURCES = [
    (r"^WhiteSur", {"icons"}, "https://github.com/vinceliuice/WhiteSur-icon-theme"),
    (r"^WhiteSur", {"cursor"}, "https://github.com/vinceliuice/WhiteSur-cursors"),
    (r"^(WhiteSur|com\.github\.vinceliuice\.WhiteSur)", {"colorscheme", "plasma_style", "aurorae", "global_theme"},
     "https://github.com/vinceliuice/WhiteSur-kde"),
]

def _theme_candidates(kind, name):
    rel = THEME_PATHS[kind].format(name)
    out = [USER_SHARE / rel] + [b / rel for b in SYS_SHARE]
    if kind in ("icons", "cursor"):
        out.append(HOME / ".icons" / name)
    if kind == "plasmoid":   # Plasma's own widgets are compiled plugins
        out += [Path(d, "qt6/plugins/plasma/applets", name + ".so") for d in
                ("/usr/lib", "/usr/lib64", "/usr/lib/x86_64-linux-gnu", "/usr/lib/aarch64-linux-gnu")]
    return out

def theme_path(kind, name):
    return next((c for c in _theme_candidates(kind, name) if c.exists()), None)

def theme_installed(kind, name):
    return theme_path(kind, name) is not None

def preset_needs(preset, layout=True):
    """(kind, name) of every theme and widget the preset uses."""
    d = preset.data.get("desktop", {})
    needs = [(k, d[k]) for k in ("colorscheme", "plasma_style", "icons", "cursor", "global_theme") if d.get(k)]
    dec = d.get("decoration")
    if dec and len(dec) > 1 and str(dec[1]).startswith("__aurorae__svg__"):
        needs.append(("aurorae", dec[1][len("__aurorae__svg__"):]))
    a = preset.path / "layout" / APPLETSRC.name
    if layout and a.exists():
        plugins = sorted(set(re.findall(r"^plugin=(.+)$", a.read_text(errors="ignore"), re.M)))
        needs += [("plasmoid", p.strip()) for p in plugins if p.strip()]
    return needs

def bundle_assets(preset):
    """Copy what only this computer has into the preset (assets/): themes and widgets installed in the home
    folder, own wallpaper pictures, converted live wallpapers and the fetch logo's picture or font. Applying it
    elsewhere puts them back."""
    out = preset.path / "assets"
    for kind, name in preset_needs(preset):
        if any(kind in kinds and re.match(pat, name) for pat, kinds, _ in THEME_SOURCES):
            continue   # downloadable when needed, no need to carry a copy
        rel = THEME_PATHS[kind].format(name)
        own = [USER_SHARE / rel] + ([HOME / ".icons" / name] if kind in ("icons", "cursor") else [])
        src = next((c for c in own if c.exists()), None)
        if not src:
            continue
        dst = out / "share" / rel
        if dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, symlinks=True)
        else:
            shutil.copy2(src, dst)
    d = preset.data["desktop"]
    choices = [d.get("lockscreen")] + [d["wallpaper"].get("all")] + list(d["wallpaper"].get("screens", {}).values())
    for c in filter(None, choices):
        if c.startswith("live:"):
            try:
                anim = json.loads(c[5:]).get("Anim")
            except ValueError:
                continue
            media = Path(anim).parent if anim else None
            if media and media.is_dir() and not (out / "live" / media.name).exists():
                shutil.copytree(media, out / "live" / media.name)
        elif c.startswith("file:"):
            f = Path(c[5:])
            shared = any(str(f).startswith(str(b) + "/") for b in [WALLS] + SYS_SHARE)
            if f.is_file() and not shared and not (out / "walls" / f.name).exists():
                (out / "walls").mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, out / "walls" / f.name)
    logo = (preset.data.get("fetch") or {}).get("logo") or {}
    used = logo.get({"image": "image", "text": "font"}.get(logo.get("source"))) or ""
    f = Path(used)
    if "/" in used and f.is_file() and RES not in f.parents and not (out / "fetch" / f.name).exists():
        (out / "fetch").mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, out / "fetch" / f.name)

def _live_media(cfg, preset_dir, log):
    """Live wallpaper settings with the converted animation found again (or copied back from the preset)."""
    from . import live
    anim, size = live.split_anim(cfg.get("Anim"))
    if not anim:
        return cfg
    found = locate(anim)
    if not found and preset_dir:
        src = Path(preset_dir) / "assets/live" / Path(anim).parent.name
        if src.is_dir():
            dst = DATA / "ascii/media" / src.name
            if not dst.exists():
                shutil.copytree(src, dst)
            found = dst / Path(anim).name
    if found and found.exists():
        return dict(cfg, Anim=str(found) + size)
    log(f"Live wallpaper {Path(anim).parent.name} is not on this computer, skipped")
    return None

def _fetch_theme(repo, log):
    log(f"Downloading {repo.rsplit('/', 1)[1]}…")
    with tempfile.TemporaryDirectory(prefix="rice-theme-") as tmp:
        r = run(["git", "clone", "--quiet", "--depth", "1", repo, tmp + "/src"], timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"could not download {repo}: {(r.stderr or '').strip()[:120]}")
        r = run(["bash", "install.sh"], timeout=600, cwd=tmp + "/src")
        if r.returncode != 0:
            raise RuntimeError(f"{repo.rsplit('/', 1)[1]} install failed: {(r.stderr or r.stdout).strip()[-160:]}")

def missing_assets(preset, layout=True):
    return [(k, n) for k, n in preset_needs(preset, layout) if not theme_installed(k, n)]

def ensure_assets(preset, log, layout=True):
    """Install the themes and widgets the preset uses but this computer lacks: from the preset's own copy,
    else from a known download. Returns what is still missing."""
    missing = missing_assets(preset, layout)
    if not missing:
        return []
    bundle = preset.path / "assets/share"
    for kind, name in list(missing):
        src = bundle / THEME_PATHS[kind].format(name)
        if src.exists():
            dst = USER_SHARE / THEME_PATHS[kind].format(name)
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst, symlinks=True)
            else:
                shutil.copy2(src, dst)
            log(f"Installed {THEME_LABEL[kind]} {name} from the preset")
    missing = missing_assets(preset, layout)
    tried = set()
    for kind, name in missing:
        for pat, kinds, repo in THEME_SOURCES:
            if kind in kinds and re.match(pat, name) and repo not in tried:
                tried.add(repo)
                try:
                    _fetch_theme(repo, log)
                except Exception as e:
                    log(f"Problem installing {name}: {e}")
    missing = missing_assets(preset, layout)
    for kind, name in missing:
        if kind == "plasmoid" and name.startswith("org.kde."):
            log(f"Not installed: widget {name}, part of a KDE package this system doesn't have; it is left out of the panel")
            continue
        where = ("Add Widgets → Get New Widgets on the panel" if kind == "plasmoid"
                 else "System Settings → Colours & Themes → Get New")
        log(f"Not installed: {THEME_LABEL[kind]} {name} (get it in {where})")
    if not missing:
        log("Everything this preset uses is installed")
    return missing

def apply_global_theme(d, parts, log):
    gt = d.get("global_theme")
    if not gt:
        return False
    if gt not in global_themes():
        log(f"Global theme {gt} is not installed, skipped")
        return False
    with_layout = bool(d.get("global_layout")) and "layout" in parts
    cmd = ["plasma-apply-lookandfeel", "-a", gt] + (["--resetLayout"] if with_layout else [])
    r = run(cmd, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:200] or "plasma-apply-lookandfeel failed")
    if with_layout:
        _wait_for_plasma()
    log(f"Global theme: {global_themes()[gt]['name']}" + (" with its panel layout" if with_layout else ""))
    return with_layout

def apply_theme(d, log):
    cur = current_theme_state()
    if d.get("plasma_style") and d["plasma_style"] != cur["plasma_style"]:
        run(["plasma-apply-desktoptheme", d["plasma_style"]])
        log(f"Plasma style: {d['plasma_style']}")
    # icons before colours: the panel and open windows only redraw their icons when the colours change
    if d.get("icons") and d["icons"] != cur["icons"]:
        helper = next((p for p in ("/usr/libexec/plasma-changeicons", "/usr/lib/plasma-changeicons", "/usr/lib64/libexec/plasma-changeicons",
                                          "/usr/lib/x86_64-linux-gnu/libexec/plasma-changeicons") if Path(p).exists()), None)
        if helper:
            run([helper, d["icons"]])
        else:
            kwrite("kdeglobals", ["Icons"], "Theme", d["icons"])
        log(f"Icons: {d['icons']}")
    if d.get("colorscheme"):
        if d.get("accent"):
            kwrite("kdeglobals", ["General"], "AccentColor", d["accent"])
            kwrite("kdeglobals", ["General"], "LastUsedCustomAccentColor", d["accent"])
        else:
            kwrite("kdeglobals", ["General"], "AccentColor", None)
        _apply_scheme(d["colorscheme"])
        log(f"Colour scheme: {d['colorscheme']}" + (f" with accent {d['accent']}" if d.get("accent") else ""))
    if d.get("cursor") and d["cursor"] != cur["cursor"]:
        run(["plasma-apply-cursortheme", d["cursor"]])
        log(f"Cursor: {d['cursor']}")
    dec = d.get("decoration")
    if dec and list(dec) != cur["decoration"]:
        kwrite("kwinrc", ["org.kde.kdecoration2"], "library", dec[0])
        kwrite("kwinrc", ["org.kde.kdecoration2"], "theme", dec[1])
        run([QDBUS, "org.kde.KWin", "/KWin", "reconfigure"])
        log("Window borders updated")

def _reload_kitty():
    run(["pkill", "-USR1", "-x", "kitty"])

# ---------------------------------------------------------------- rounded corners (KWin effect)
# kitty cannot round its own window. Corners come from the window decoration (only with a title bar)
# or from the KWin "Rounded Corners" effect (github.com/matinlotfali/KDE-Rounded-Corners), which rounds
# every window, with or without a title bar.
CORNERS_ID = "kwin4_effect_shapecorners"
CORNERS_URL = "https://github.com/matinlotfali/KDE-Rounded-Corners"
PROJECT_URL = "https://github.com/schpeterzon/rice-studio"
COPR_REPO = ("https://copr.fedorainfracloud.org/coprs/matinlotfali/KDE-Rounded-Corners/repo/"
             "fedora-$(rpm -E %fedora)/matinlotfali-KDE-Rounded-Corners-fedora-$(rpm -E %fedora).repo")

def border_engine(t):
    """'effect' = outline drawn by the Rounded Corners effect (rounded, all windows),
    'kitty' = kitty draws it (square, kitty only), None = no border."""
    if int(t.get("border", 0) or 0) <= 0:
        return None
    return "effect" if (t.get("rounded") and corners_ready()) else "kitty"

KITTY_SHAPE = ("draw_window_borders_for_", "window_border_width", "tab_bar_margin_")

def kitty_shape_lines(t):
    """The kitty.conf lines that follow the window's shape: its own border, and tabs that keep clear of round corners."""
    lines = []
    if border_engine(t) == "kitty":
        lines += ["draw_window_borders_for_single_window yes",
                  f"window_border_width         {int(t['border'])}px"]
    if t.get("rounded") and not t.get("titlebar"):
        r = int(t.get("radius", 12)) * 0.75     # px to pt
        lines += [f"tab_bar_margin_width        {max(t['padding'], r) / 2:g}",
                  f"tab_bar_margin_height       {r / 8:g} 0",
                  f"tab_bar_margin_color        {t['colors']['background']}"]
    return lines

def corners_plugin():
    """The effect's file, or None when it isn't installed."""
    dirs = ["/usr/lib/qt6/plugins", "/usr/lib64/qt6/plugins", "/usr/lib/x86_64-linux-gnu/qt6/plugins",
            str(HOME / ".local/lib/qt6/plugins"), str(HOME / ".local/lib64/qt6/plugins")]
    return next((so for so in (Path(d, "kwin/effects/plugins", CORNERS_ID + ".so") for d in dirs) if so.exists()), None)

_corners = {}    # KWin's answer for each build of the effect: previews ask on every redraw

def corners_status():
    """(state, KWin version the effect was built for, KWin version installed). KWin only loads an effect built for
    exactly its own version, so every KWin update stops this one until it is built again.
    'missing', 'outdated' = needs that rebuild, 'relogin' = fits, but an older KWin is still running, 'ready'."""
    so = corners_plugin()
    if not so:
        return "missing", "", ""
    libs = (os.path.realpath(f"{d}/libkwin.so.6") for d in ("/usr/lib", "/usr/lib64", "/usr/lib/x86_64-linux-gnu"))
    kwin = next((m[1] for m in (re.search(r"\.so\.(\d+\.[\d.]+)$", lib) for lib in libs) if m), "")
    key = (so, so.stat().st_mtime_ns, kwin)
    if key not in _corners:
        m = re.search(rb"org\.kde\.kwin\.EffectPluginFactory(\d+\.[\d.]+)", so.read_bytes())
        built = m[1].decode() if m else ""
        works = run([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.isEffectSupported", CORNERS_ID], 5).stdout.strip()
        if works == "true" or not works and (built == kwin or not built or not kwin):    # no answer: go by the versions
            state = "ready"
        else:
            state = "relogin" if built and built == kwin else "outdated"
        _corners[key] = state, built, kwin
    return _corners[key]

def corners_ready():
    return corners_status()[0] == "ready"

def corners_problem():
    """What keeps KWin from rounding corners, or '' when nothing does."""
    state, built, kwin = corners_status()
    versions = f"KWin {built}, but this system has {kwin}" if built and kwin else "another version of KWin"
    return {"missing": "The Rounded Corners effect for KWin is not installed",
            "outdated": f"The Rounded Corners effect was built for {versions}. It has to be built again",
            "relogin": "The Rounded Corners effect starts after you log out and back in, an older KWin is still running",
            }.get(state, "")

def corners_state():
    on = kread("kwinrc", ["Plugins"], CORNERS_ID + "Enabled", "true") == "true"   # KWin runs it unless told not to
    try:
        radius = int(float(kread("kwinrc", ["Round-Corners"], "Size", "20")))
    except ValueError:
        radius = 20
    return on, radius

def package_manager():
    if Path("/run/ostree-booted").exists():
        return "ostree"
    for pm in ("pacman", "dnf", "zypper", "apt-get"):
        if shutil.which(pm):
            return pm
    return None

def corners_install_cmd():
    """Shell command that installs the effect on this system or builds it again, or None (then point to CORNERS_URL)."""
    pm = package_manager()
    if pm == "pacman":
        so = corners_plugin()
        name = so and run(["pacman", "-Qoq", str(so)]).stdout.strip() or "kwin-effect-rounded-corners"
        for aur in ("paru", "yay"):     # built here, so it fits this KWin. CachyOS's package can lag behind its KWin
            if shutil.which(aur):
                return f"{aur} -S --rebuild aur/{name}"
        if run(["pacman", "-Si", "paru"]).returncode == 0:      # CachyOS has it, Arch doesn't
            return f"sudo pacman -S --needed base-devel paru && paru -S --rebuild aur/{name}"
        return None
    if pm == "dnf":
        return "sudo dnf copr enable -y matinlotfali/KDE-Rounded-Corners && sudo dnf install -y kwin-effect-roundcorners"
    if pm == "ostree":
        return (f"sudo curl -fsSLo /etc/yum.repos.d/kde-rounded-corners.repo \"{COPR_REPO}\" && "
                "sudo rpm-ostree install kwin-effect-roundcorners && echo 'Done. Reboot to finish.'")
    return None

def apply_corners(t, log):
    if "rounded" not in t:          # presets made before this option existed: leave KWin alone
        return
    want, radius = bool(t["rounded"]), int(t.get("radius", 12))
    if not corners_plugin():
        if want:
            log(f"No rounded corners: {corners_problem()}")
        return
    kwrite("kwinrc", ["Plugins"], CORNERS_ID + "Enabled", "true" if want else "false")
    G = ["Round-Corners"]
    if want:
        kwrite("kwinrc", G, "Size", radius)
    if want and t.get("mode") != "raw":   # a saved desktop has its own outline, which came back with kwinrc
        kwrite("kwinrc", G, "InactiveCornerRadius", radius)
        width = int(t.get("border", 0) or 0)
        col = t.get("border_color") or t["colors"].get("accent", t["colors"]["color4"])
        r_, g_, b_ = (int(col.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        ina = t["colors"]["color8"].lstrip("#")
        kwrite("kwinrc", G, "OutlineThickness", width)
        kwrite("kwinrc", G, "InactiveOutlineThickness", min(width, 1) if width else 0)
        kwrite("kwinrc", G, "OutlineColor", f"{r_},{g_},{b_}")
        kwrite("kwinrc", G, "InactiveOutlineColor", ",".join(str(int(ina[i:i + 2], 16)) for i in (0, 2, 4)))
        kwrite("kwinrc", G, "ActiveOutlineUseCustom", "true")
        kwrite("kwinrc", G, "ActiveOutlineUsePalette", "false")
        kwrite("kwinrc", G, "InactiveOutlineUseCustom", "true")
        kwrite("kwinrc", G, "InactiveOutlineUsePalette", "false")
        kwrite("kwinrc", G, "ActiveOutlineAlpha", 255 if width else 0)
        kwrite("kwinrc", G, "SecondOutlineThickness", 0)
        kwrite("kwinrc", G, "InactiveSecondOutlineThickness", 0)
        for key in ("DisableRoundTile", "DisableOutlineTile", "UseSquircleShape"):
            kwrite("kwinrc", G, key, "false")       # tiled windows too, with the curve the preview shows
    run([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects." + ("loadEffect" if want else "unloadEffect"), CORNERS_ID])
    if want:
        run([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.reconfigureEffect", CORNERS_ID])
        if not corners_ready():
            log(f"No rounded corners yet: {corners_problem()}")
            return
    log((f"Rounded corners: {radius}px" + (f", {t.get('border')}px border" if t.get("border") else "")) if want
        else "Rounded corners: off")

def finish_corners(log=print):
    """The effect works now: give the preset in use the corners and border it couldn't get when it was applied."""
    ref = current_preset_id()
    p = preset_by_builtin_or_id(ref) if ref else None
    t = p.data["terminal"] if p else {}
    apply_corners(t, log)
    conf = CFG / "kitty" / "kitty.conf"
    if t and t.get("mode") != "raw" and conf.exists():
        lines = conf.read_text().splitlines()
        if lines and "Rice Studio" in lines[0]:     # drops kitty's own border, the stand-in while the effect was off
            lines = [l for l in lines if not l.startswith(KITTY_SHAPE)]
            at = next((i for i, l in enumerate(lines, 1) if l.startswith("hide_window_decorations")), len(lines))
            conf.write_text("\n".join(lines[:at] + kitty_shape_lines(t) + lines[at:]) + "\n")
            _reload_kitty()

# ---------------------------------------------------------------- see-through while moving (KWin Translucency effect)
def moving_state():
    """Opacity in percent of windows while they are moved or resized; 100 = unchanged."""
    if kread("kwinrc", ["Plugins"], "translucencyEnabled", "false") != "true":
        return 100
    try:
        return int(float(kread("kwinrc", ["Effect-translucency"], "MoveResize", "80")))
    except ValueError:
        return 100

def apply_moving(t, log):
    if "move_opacity" not in t:     # presets made before this option existed: leave KWin alone
        return
    val = max(10, min(100, int(t["move_opacity"])))
    on = kread("kwinrc", ["Plugins"], "translucencyEnabled", "false") == "true"
    if val >= 100 and not on:
        return
    # only the move/resize value is touched, so other Translucency settings the user made stay as they are
    kwrite("kwinrc", ["Effect-translucency"], "MoveResize", val)
    if val < 100 and not on:
        kwrite("kwinrc", ["Plugins"], "translucencyEnabled", "true")
        run([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.loadEffect", "translucency"])
    run([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.reconfigureEffect", "translucency"])
    log(f"Windows while moving: {val}% opaque" if val < 100 else "Windows while moving: unchanged")

# ---------------------------------------------------------------- blur strength (KWin blur effect)
# On KDE, kitty's background_blur only switches blur on; how strong it is comes from KWin's blur effect.
def blur_strength_state():
    try:
        return int(float(kread("kwinrc", ["Effect-blur"], "BlurStrength", "10")))
    except ValueError:
        return 10

def apply_blur_strength(t, log):
    if "kwin_blur" not in t:         # presets that never set it leave KWin alone
        return
    val = max(1, min(15, int(t["kwin_blur"])))
    kwrite("kwinrc", ["Effect-blur"], "BlurStrength", val)
    run([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.reconfigureEffect", "blur"])
    log(f"Blur strength: {val}")

# ---------------------------------------------------------------- wobbly windows (KWin effect)
# The "Wobbliness" steps of KWin's own settings page: (name, stiffness, drag, move factor)
WOBBLY_SETS = [("Subtle", 15, 80, 10), ("Gentle", 10, 85, 10), ("Medium", 6, 90, 10), ("Loose", 3, 92, 20), ("Jelly", 1, 97, 25)]

def wobbly_state():
    G = ["Effect-wobblywindows"]
    def num(k, d):
        try:
            return int(float(kread("kwinrc", G, k, str(d))))
        except ValueError:
            return d
    flag = lambda k, d: kread("kwinrc", G, k, "true" if d else "false").lower() == "true"
    return {"on": kread("kwinrc", ["Plugins"], "wobblywindowsEnabled", "false").lower() == "true",
            "level": max(0, min(4, num("WobblynessLevel", 0))), "advanced": flag("AdvancedMode", False),
            "stiffness": num("Stiffness", 15), "drag": num("Drag", 80), "move_factor": num("MoveFactor", 10),
            "move": flag("MoveWobble", True), "resize": flag("ResizeWobble", True)}

def apply_wobbly(t, log):
    w = t.get("wobbly")
    if not w:                        # presets that never set it leave KWin alone
        return
    on, G = bool(w.get("on")), ["Effect-wobblywindows"]
    b = lambda v: "true" if v else "false"
    kwrite("kwinrc", ["Plugins"], "wobblywindowsEnabled", b(on))
    kwrite("kwinrc", G, "WobblynessLevel", int(w.get("level", 0)))
    kwrite("kwinrc", G, "AdvancedMode", b(w.get("advanced")))
    kwrite("kwinrc", G, "Stiffness", int(w.get("stiffness", 15)))
    kwrite("kwinrc", G, "Drag", int(w.get("drag", 80)))
    kwrite("kwinrc", G, "MoveFactor", int(w.get("move_factor", 10)))
    kwrite("kwinrc", G, "MoveWobble", b(w.get("move", True)))
    kwrite("kwinrc", G, "ResizeWobble", b(w.get("resize", True)))
    run([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects." + ("loadEffect" if on else "unloadEffect"), "wobblywindows"])
    if on:
        run([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.reconfigureEffect", "wobblywindows"])
    name = "custom" if w.get("advanced") else WOBBLY_SETS[max(0, min(4, int(w.get("level", 0))))][0].lower()
    log(f"Wobbly windows: {name}" if on else "Wobbly windows: off")

def _own_theme(d, look):
    """What a preset leaves open stays as it is, except what the look in use brought: that goes back."""
    now, brought = theme_of(current_theme_state()), look.data.get("theme") or {} if look else {}
    back = [k for k in ("icons", "cursor", "plasma_style", "decoration") if not d.get(k) and look and now[k] == brought.get(k)]
    return {**d, **{k: look.theme[k] for k in back}}

def apply_terminal(preset, log, look=None):
    t, sh = preset.data["terminal"], preset.data["shell"]
    kdir = CFG / "kitty"
    kdir.mkdir(parents=True, exist_ok=True)
    if t.get("mode") == "raw":
        src = preset.path / "cli" / "kitty"
        if src.exists():
            for f in src.rglob("*"):
                rel = f.relative_to(src)
                if f.is_dir():
                    (kdir / rel).mkdir(parents=True, exist_ok=True)
                else:
                    tgt = kdir / rel
                    if tgt.is_symlink():
                        tgt.unlink()
                    shutil.copy2(f, tgt)
            log("Your saved kitty config restored")
        conf = kdir / "kitty.conf"
        text = rawconf.text_of(conf)
        if not (src / "kitty.conf").exists() and text and ("Rice Studio" in text[:200] or look and look.family and look.family in text.lower()):
            conf.unlink()   # there was none back then: remove the one we generated, or the one of the look that leaves
            log("kitty: back to its own defaults")
    else:
        conf = kdir / "kitty.conf"
        if conf.is_symlink():
            conf.unlink()
        conf.write_text(kitty_conf(t, sh.get("zsh") and sh.get("mode") != "raw"))
        log(f"kitty: {t['colors'].get('name', 'custom')} · {t['font']} {t['size']}"
            + (" · title bar" if t.get("titlebar") else ""))
    apply_corners(t, log)
    apply_moving(t, log)
    apply_wobbly(t, log)
    apply_blur_strength(t, log)
    _reload_kitty()

def _fetch_hook(preset, log, undo=False):
    """A preset's shell files must not undo the Fetch tab's choice of what new terminals show. Undo goes
    further: if they showed nothing of ours back then, nothing of ours stays in the shell files."""
    try:
        from . import fetch
        if undo and not preset.data.get("start_hook", True):   # older restore points don't say
            fetch.remove_start_hook(log)
        else:
            fetch.install_start_hook(log=log)
    except Exception as e:
        log(f"Could not set what new terminals show: {e}")

def apply_shell(preset, log, undo=False, look=None):
    """look: the look that leaves (see watch.Before), its lines in .zshrc leave with it."""
    from . import shellrc
    sh = preset.data["shell"]
    if sh.get("mode") == "raw":
        cli = preset.path / "cli"
        present = json.loads((cli / "present.json").read_text()) if (cli / "present.json").exists() else []
        for name, tgt in (("zshrc", HOME / ".zshrc"), ("starship.toml", CFG / "starship.toml")):
            ours = "Rice Studio" in rawconf.text_of(tgt)[:400]
            if name == "zshrc" and not preset.is_backup and (name in present or ours):
                shellrc.put(rawconf.text_of(cli / name), rawconf.text_of(cli / "zshrc.base"), log, look)
            elif name == "zshrc" and name in present:
                shellrc.restore(cli)
            elif name in present:
                shutil.copy2(cli / name, tgt)
            elif ours:
                tgt.unlink()  # this preset had no such file - remove the one we generated
            elif name == "zshrc":
                shellrc.leave(look)
        log("Your saved shell files restored")
        _fetch_hook(preset, log, undo)
        return
    (CFG / "starship.toml").write_text(starship_toml(sh, preset.data["terminal"]["colors"]))
    if sh.get("zsh"):
        shellrc.put(shellrc.template(), log=log, look=look)
        if not find_zsh():
            log("Note: zsh is not installed yet: " + install_hint("zsh"))
    else:
        shellrc.leave(look)
    _fetch_hook(preset, log)
    log(f"Prompt: {sh.get('prompt', 'informative')}")

def _apply_fetch(preset, log, undo=False):
    from . import fetch
    fetch.use_saved(preset.data["fetch"], preset.path, log)
    if undo and not preset.data.get("start_hook", True):
        fetch.remove_start_hook(log)

def missing_parts(preset, look=None):
    """Parts this preset has nothing saved for: applying it leaves them as they are. look: what the desktop was like before
    the look in use (see watch.Before). A part that look changed goes back to how it was before it."""
    d, k = preset.data, preset.data["desktop"]
    panels = (d.get("layout") or {}).get("captured") or (k.get("global_theme") and k.get("global_layout"))
    return {p for p, there in (("layout", panels or look and look.own_panels()), ("fetch", d.get("fetch")),
                               ("system", d.get("system") or k.get("global_theme") or look)) if not there}

def apply(preset, parts=None, log=print, restore_point=True):
    from . import watch
    with watch.applying(log):
        return _apply(preset, set(parts or PARTS), log, restore_point)

def _apply(preset, parts, log, restore_point):
    from . import details, watch
    known = watch.before()
    look, point = known or watch.guess(), None      # the look in use: what it brought leaves with it
    parts -= missing_parts(preset, look)
    if restore_point:
        log("Saving a restore point first…")
        back = preset.path.parent == BACKUPS
        point = make_restore_point("Before going back to a restore point" if back else f"Before applying {preset.name}")
    errors = []
    d = preset.data["desktop"]
    if parts & {"theme", "layout", "system"}:
        try:
            details.install(preset, log)
            ensure_assets(preset, log, layout="layout" in parts)
        except Exception as e:
            log(f"Could not install everything this preset uses: {e}")
    if d.get("global_theme") and parts & {"theme", "layout"}:
        try:   # first: it can reset panels and wallpapers, the preset's own settings follow
            if apply_global_theme(d, parts, log):
                parts.discard("layout")     # the theme's layout replaced the panels
        except Exception as e:
            errors.append(f"Global theme: {e}")
            log(f"Problem with the global theme: {e}")
    undo = preset.is_backup or preset.data.get("builtin") == "original"
    panels = preset if (preset.path / "layout" / APPLETSRC.name).exists() or not (look and look.point) else look.point
    change = []
    def first():
        change.append(details.Change(preset, parts, look, exact=preset.is_backup))
        change[0].first(log)
    steps = [("system", True, first),       # always: some of what a look changed belongs to other parts
             ("layout", "layout" in parts, lambda: apply_layout(panels, log, kwin=panels is preset)),  # it replaces wallpaper config too
             ("wallpaper", "wallpaper" in parts, lambda: apply_wallpapers(d, log, preset.path, undo)),
             ("theme", "theme" in parts, lambda: apply_theme(_own_theme(d, look), log)),
             ("terminal", "terminal" in parts, lambda: apply_terminal(preset, log, look)),
             ("shell", "shell" in parts, lambda: apply_shell(preset, log, undo, look)),
             ("fetch", "fetch" in parts, lambda: _apply_fetch(preset, log, undo)),
             ("system", True, lambda: change and change[0].last(log)),
             ("system", parts & {"system", "layout", "terminal"}, lambda: details.sync_effects(log)),
             ("system", True, lambda: watch.after_apply(preset, parts, known, point))]
    steps = [(part, fn) for part, on, fn in steps if on]
    tell = getattr(log, "step", None)       # a window that shows how far it is
    for i, (part, fn) in enumerate(steps):
        if tell:
            tell(part, i, len(steps))
        try:
            fn()
        except Exception as e:
            errors.append(f"{PARTS[part][0]}: {e}")
            log(f"Problem with {PARTS[part][0].lower()}: {e}")
    if not preset.is_backup or "in_use" in preset.data:
        set_current(preset.data["in_use"] if preset.is_backup else preset.id)
    log("Done" if not errors else f"Done with {len(errors)} problem(s)")
    return errors

def launcher_path():
    """The rice-studio command, for what runs it later: the schedule, the background check, a terminal."""
    return shutil.which("rice-studio") or str(Path(sys.argv[0]).resolve())

def set_current(preset_id):
    (STATE / "current").write_text(preset_id or "")

def current_preset_id():
    f = STATE / "current"
    return f.read_text().strip() if f.exists() else None


# ---------------------------------------------------------------- schedule (systemd user timer)
SCHED = STATE / "schedule.json"
UNIT_DIR = CFG / "systemd/user"

def load_schedule():
    if SCHED.exists():
        return json.loads(SCHED.read_text())
    return {"enabled": False, "slots": [{"time": "07:00", "preset": "day"}, {"time": "17:00", "preset": "slate"},
                                         {"time": "21:00", "preset": "night"}]}

def save_schedule(s, launcher):
    """Saves the times and sets the timer. Returns the look that belongs to this moment if the change made it a
    different one: the timer only fires at the next time, so the caller switches to it (see start_scheduled)."""
    before = _due(load_schedule()) if SCHED.exists() else None
    SCHED.write_text(json.dumps(s, indent=2))
    UNIT_DIR.mkdir(parents=True, exist_ok=True)
    svc, tmr = UNIT_DIR / "rice-studio.service", UNIT_DIR / "rice-studio.timer"
    if not s["enabled"] or not s["slots"]:
        run(["systemctl", "--user", "disable", "--now", "rice-studio.timer"])
        return None
    svc.write_text(f"[Unit]\nDescription=Rice Studio scheduled look\nAfter=plasma-plasmashell.service\n\n"
                   f"[Service]\nType=oneshot\nExecStart={launcher} apply-scheduled\n")
    cal = "\n".join(f"OnCalendar=*-*-* {x['time']}:00" for x in s["slots"])
    tmr.write_text(f"[Unit]\nDescription=Rice Studio schedule\n\n[Timer]\n{cal}\nOnStartupSec=20\nPersistent=true\n\n"
                   f"[Install]\nWantedBy=timers.target\n")
    run(["systemctl", "--user", "daemon-reload"])
    run(["systemctl", "--user", "enable", "--now", "rice-studio.timer"])
    due = _due(s)
    return due if due != before else None

def _due(s):
    return scheduled_preset() if s["enabled"] else None

def start_scheduled(wait=False):
    """Switch to the look the schedule has for now, the way the timer does it."""
    return run(["systemctl", "--user", "start", *([] if wait else ["--no-block"]), "rice-studio.service"], timeout=300)

def scheduled_preset(now=None):
    s = load_schedule()
    if not s["slots"]:
        return None
    now = now or datetime.now().strftime("%H:%M")
    slots = sorted(s["slots"], key=lambda x: x["time"])
    pick = slots[-1]
    for x in slots:
        if x["time"] <= now:
            pick = x
    return pick["preset"]

def preset_by_builtin_or_id(ref):
    for p in list_presets():
        if p.id == ref or p.data.get("builtin") == ref:
            return p
    return find_preset(ref)


# ---------------------------------------------------------------- first run
def ensure_builtins():
    have = {p.data.get("builtin") for p in list_presets()}
    defs = [("night", "Night", "night", "BreezeDark", "night"),
            ("day", "Day", "day", "BreezeLight", "day"),
            ("moss", "Moss", "neutral-moss", "BreezeDark", "neutral-moss"),
            ("slate", "Slate", "neutral-slate", "BreezeDark", "neutral-slate")]
    for i, (bid, name, wall, scheme, pal) in enumerate(defs):
        if bid in have:
            continue
        d = default_preset(name)
        d["builtin"] = bid
        d["pinned_order"] = 10 + i
        colors = palettes.palette_copy(pal)
        d["desktop"].update({"wallpaper": {"all": wall, "screens": {}}, "lockscreen": wall,
                             "colorscheme": scheme, "accent": colors["accent"]})
        d["terminal"]["colors"] = colors
        d["description"] = {"night": "Deep black for the OLED, cool blue accent", "day": "Light fjord blues for daytime",
                            "moss": "Muted greens, easy any time", "slate": "Warm sand on slate, good for evenings"}[bid]
        new_preset(d)
    if not any(p.data.get("builtin") == "original" for p in list_presets()):
        p = capture_current("My desktop (original)", description="Snapshot of your setup before Rice Studio")
        p.data["builtin"] = "original"
        p.data["pinned_order"] = 0
        p.save()
