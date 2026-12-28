"""Live ASCII wallpapers for Plasma: the wallpaper plugin, the built-in scenes, converted pictures and
videos (see asciiart.convert), and plain video files (for example a pack of ready-made ASCII videos)."""
import hashlib, json, os, shutil, subprocess, tempfile, threading, time
from pathlib import Path
from urllib.parse import urlencode

from . import asciiart, core

PLUGIN_ID = "dev.rice.asciiwallpaper"
SRC = core.RES / "ascii"
ENGINE = SRC / "engine/index.html"
PLUGIN_SRC = SRC / "plasma"
INSTALLED = core.HOME / ".local/share/plasma/wallpapers" / PLUGIN_ID
LDATA = core.DATA / "ascii"
MEDIA = LDATA / "media"
SETTINGS = LDATA / "settings.json"

SCENES = [
    ("eye", "Eye", "Follows the pointer and blinks; the pupil reacts to distance and sound"),
    ("valley", "Valley", "Sunset mountains with parallax, drifting clouds and birds that scatter"),
    ("rain", "Rain", "Falling characters that part around the pointer"),
    ("plasma", "Plasma", "A colour field; waves spread from the pointer and from clicks"),
    ("warp", "Warp", "A starfield flying toward the pointer"),
    ("tide", "Tide", "A moonlit sea; the moon follows the pointer and clicks splash"),
    ("ember", "Ember", "Fire, and the pointer leaves flames behind"),
    ("field", "Field", "A flow field that swirls around the pointer"),
    ("lake", "Lake", "A moonlit lake under snowy peaks; the pointer drags ripples through the water and parts the clouds, clicks drop a stone or shoot a star"),
    ("aurora", "Aurora", "Northern lights over mountains and a lake; the curtains lean toward the pointer, clicks send a pulse through them"),
    ("pines", "Pines", "A pine forest at dusk with drifting fog; fireflies gather around the pointer, clicks scatter them"),
    ("meadow", "Meadow", "Rolling hills, a lone tree and clouds; the grass bends away from the pointer, clicks send a gust and blow leaves"),
    ("ocean", "Ocean", "Waves rolling onto a beach at sunset; the sun follows the pointer, clicks splash"),
    ("dunes", "Dunes", "Desert dunes under the Milky Way, lit from the pointer's side; clicks shoot stars"),
    ("snowfall", "Snowfall", "Snowy mountains and a lit cabin; snow swirls around the pointer, clicks blow it away"),
]
COLORS = {"source": "Original colours", "green": "Green terminal", "amber": "Amber", "ice": "Ice blue",
          "mono": "Monochrome", "sunset": "Sunset"}


def default_settings():
    return {"size": 16, "media_size": 10, "fps": 30, "auto": 0, "audio": False, "color": "source", "last_video": ""}

def load_settings():
    s = default_settings()
    try:
        s.update(json.loads(SETTINGS.read_text()))
    except (OSError, ValueError):
        pass
    return s

def save_settings(s):
    LDATA.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=2))


# ------------------------------------------------------------ plugin
def _src_hash():
    h = hashlib.sha1()
    for f in sorted([ENGINE] + [p for p in PLUGIN_SRC.rglob("*") if p.is_file()]):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:16]

def plugin_installed():
    return (INSTALLED / "metadata.json").exists()

def plugin_current():
    stamp = INSTALLED / "contents/rice-build.txt"
    return stamp.exists() and stamp.read_text().strip() == _src_hash()

def install_plugin(log=print):
    tmp = Path(tempfile.mkdtemp(prefix="rice-ascii-plugin-"))
    try:
        build = tmp / PLUGIN_ID
        shutil.copytree(PLUGIN_SRC, build)
        (build / "contents/engine").mkdir(parents=True, exist_ok=True)
        shutil.copy2(ENGINE, build / "contents/engine/index.html")
        (build / "contents/rice-build.txt").write_text(_src_hash())
        tool = shutil.which("kpackagetool6")
        ok = False
        if tool:
            r = core.run([tool, "--type", "Plasma/Wallpaper", "--upgrade" if plugin_installed() else "--install", str(build)])
            ok = r.returncode == 0
        if not ok:   # kpackagetool6 missing or unhappy: a user wallpaper package is just this folder
            shutil.rmtree(INSTALLED, ignore_errors=True)
            INSTALLED.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(build, INSTALLED)
        log("ASCII wallpaper plugin installed for Plasma")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def remove_plugin(log=print):
    tool = shutil.which("kpackagetool6")
    if tool:
        core.run([tool, "--type", "Plasma/Wallpaper", "--remove", PLUGIN_ID])
    shutil.rmtree(INSTALLED, ignore_errors=True)
    log("ASCII wallpaper plugin removed")


# ------------------------------------------------------------ what to show
# The size of a converted picture's characters is written behind its path, so looks and restore points keep
# it, and a Plasma that is still running an older version of the plugin shows it too.
SIZE = "#size="

def split_anim(anim):
    """("/…/anim.js", "#size=10") of a plugin setting; the second is empty when no size was chosen."""
    path, mark, size = str(anim or "").partition(SIZE)
    return path, mark + size

def config_for(kind, value, s=None):
    """Plugin settings for a scene id, a converted anim.js path or a video path."""
    s = s or load_settings()
    if kind == "scene":
        return {"Mode": "scene", "Scene": value, "FontSize": int(s["size"]), "AutoCycle": int(s["auto"]),
                "Fps": int(s["fps"]), "Audio": bool(s["audio"])}
    if kind == "anim":
        return {"Mode": "anim", "Anim": f"{split_anim(value)[0]}{SIZE}{max(4, min(40, int(s['media_size'])))}", "Color": s["color"], "Fps": int(s["fps"]), "Audio": bool(s["audio"])}
    if kind == "video":
        return {"Mode": "video", "Video": str(value)}
    raise ValueError(kind)

def choice_for(cfg):
    """A preset wallpaper choice ("live:{...}") for these settings, so presets can carry live wallpapers."""
    return "live:" + json.dumps(cfg, separators=(",", ":"))

def set_wallpaper(cfg, screen=None, log=print, restore_point=True):
    """Switch screen (or every screen) to the ASCII plugin with these settings."""
    from . import watch
    if not plugin_installed() or not plugin_current():
        install_plugin(log)
    if cfg["Mode"] == "anim" and SIZE in cfg["Anim"]:
        refine(Path(cfg["Anim"]).parent, log)
    with watch.applying(log):
        _set_wallpaper(cfg, screen, log, restore_point)

def _set_wallpaper(cfg, screen, log, restore_point):
    if restore_point:
        log("Saving a restore point first…")
        core.make_restore_point("Before a live ASCII wallpaper")
    js = ("const c=" + json.dumps(cfg) + ";const only=" + json.dumps(screen) + ";"
          "for (const d of desktops()) { if (only !== null && d.screen !== only) continue;"
          f" const was=d.wallpaperPlugin; d.wallpaperPlugin='{PLUGIN_ID}'; d.currentConfigGroup=['Wallpaper','{PLUGIN_ID}','General'];"
          f" if (was !== '{PLUGIN_ID}') d.writeConfig('Before', was);"   # for back_to_picture
          " for (const k in c) d.writeConfig(k, c[k]); }")
    core.plasma_js(js)
    what = cfg.get("Scene") if cfg["Mode"] == "scene" else Path(cfg.get("Anim") or cfg.get("Video") or "").parent.name or cfg.get("Video")
    log(f"Live wallpaper: {what}" + ("" if screen is None else f" on screen {screen + 1}"))

def current():
    """{screen: {"plugin": id, ...plugin settings}} for the current activity."""
    js = ("var o={};for(const d of desktops()){var e={plugin:d.wallpaperPlugin};"
          f"if(d.wallpaperPlugin=='{PLUGIN_ID}'){{d.currentConfigGroup=['Wallpaper','{PLUGIN_ID}','General'];"
          "for(const k of ['Mode','Scene','Anim','Video'])e[k]=String(d.readConfig(k));}"
          "if(!(d.screen in o))o[d.screen]=e;}print(JSON.stringify(o));")
    try:
        return {int(k): v for k, v in json.loads(core.plasma_js(js).strip()).items()}
    except Exception:
        return {}

def back_to_picture(log=print, only=None):
    """Switch live wallpapers off, on every screen or only on those listed. Plasma keeps the settings of every wallpaper type, so going back to the
    type that was there before brings back the same picture, slideshow or colour."""
    js = (f"var n=0;const only={json.dumps(only)};for(const d of desktops()){{if(d.wallpaperPlugin!='{PLUGIN_ID}'||only&&!only.includes(d.screen))continue;"
          f"d.currentConfigGroup=['Wallpaper','{PLUGIN_ID}','General'];"
          "d.wallpaperPlugin=String(d.readConfig('Before')||'org.kde.image');n++;}print(n);")
    from . import watch
    with watch.applying(log):
        n = int(core.plasma_js(js).strip() or 0)
    log(f"Live wallpaper switched off on {n} screen(s)" if n else "No live wallpaper is on")


# ------------------------------------------------------------ converted media
def media_library():
    items = []
    if MEDIA.exists():
        for d in sorted(MEDIA.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                info = json.loads((d / "info.json").read_text())
            except (OSError, ValueError):
                continue
            info.update(dir=str(d), anim=str(d / "anim.js"), thumb=str(d / "thumb.png") if (d / "thumb.png").exists() else None)
            items.append(info)
    return items

def lost(info):
    """An older conversion that only has the characters it was made with, and can't be made again."""
    if info.get("view"):
        return False
    try:
        made = time.mktime(time.strptime(info["created"], "%Y-%m-%dT%H:%M:%S"))
        return os.stat(info["source"]).st_mtime > made + 1
    except (OSError, KeyError, ValueError):
        return True

_refining = threading.Lock()

def refine(folder, log=print):
    """Conversions used to hold only as much detail as was asked for. Make such a one again from its file, so
    its characters can be any size. Where no size is chosen it looks the way it did."""
    folder = Path(folder)
    with _refining:      # the preview and "Use as wallpaper" may both ask for it
        _refine(folder, log)

def _refine(folder, log):
    try:
        info = json.loads((folder / "info.json").read_text())
        if info.get("view") or lost(info):
            return
        was, seconds = folder.stat(), (info["frames"] + .5) / info["fps"]
        if asciiart.detail(info["source"], info["fps"], seconds) < info["cols"] * 1.2:
            new = dict(info, view=info["cols"])      # a long video, made with all the detail there is room for
        else:
            if plugin_installed() and not plugin_current():
                install_plugin(log)      # the older engine would draw every bit of the new detail
            new = asciiart.convert(info["source"], folder, name=info.get("name"), fps=info["fps"],
                                   seconds=seconds, view=info["cols"], log=log)
        (folder / "info.json").write_text(json.dumps(dict(new, created=info["created"]), indent=2))
        os.utime(folder, ns=(was.st_atime_ns, was.st_mtime_ns))      # its place in the list
    except Exception as e:
        log(f"{folder.name} stays as it is: {e}")

def convert(src, name=None, cols=None, fps=12, seconds=10, log=print):
    base = core.slug(name or Path(src).stem) or "media"
    dest, n = MEDIA / base, 2
    while dest.exists():
        dest, n = MEDIA / f"{base}-{n}", n + 1
    try:
        return asciiart.convert(src, dest, name=name or Path(src).stem, cols=cols, fps=fps, seconds=seconds, log=log)
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise

def delete_media(item, log=print):
    """Remove a conversion. Screens that show it get their picture back first, or they would be left empty."""
    on = [s for s, c in current().items() if c.get("Mode") == "anim" and Path(split_anim(c["Anim"])[0]).parent == Path(item["dir"])]
    if on:
        back_to_picture(log, on)
    shutil.rmtree(item["dir"], ignore_errors=True)


# ------------------------------------------------------------ browser preview
def preview(params):
    """Open the engine in the default browser. A small redirect page carries the query string,
    because some openers drop it from file:// links."""
    LDATA.mkdir(parents=True, exist_ok=True)
    url = ENGINE.resolve().as_uri() + "?" + urlencode({k: v for k, v in params.items() if v not in (None, "")})
    page = LDATA / "preview.html"
    page.write_text(f"<!doctype html><meta charset=utf-8><title>ASCII preview</title><script>location.replace({json.dumps(url)})</script>")
    subprocess.Popen(["xdg-open", str(page)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return url
