"""Command line for live ASCII wallpapers, the converter and the fastfetch configurator."""
import os, sys
from pathlib import Path

HELP = """\
Live ASCII wallpapers
  rice-studio live                          list scenes and your converted pictures/videos
  rice-studio live NAME [--screen N]        use a scene (eye, lake, aurora…), a conversion, or a video file
         [--size 16] [--fps 30] [--auto SECONDS] [--audio] [--color source|green|amber|ice|mono|sunset]
  rice-studio live preview NAME             open a scene or conversion in the browser
  rice-studio live off                      back to the wallpaper that was there before
  rice-studio live install                  (re)install the Plasma wallpaper plugin

Converter
  rice-studio ascii convert FILE [--name NAME] [--fps 12] [--seconds 10] [--play]
         [--cols N]                         keep only N characters across, for a smaller file
  rice-studio ascii play NAME               play a conversion in this terminal

fastfetch
  rice-studio fetch                         show it with the saved settings (animated)
  rice-studio fetch apply [--logo shape:orbit|text:WORD|image:PATH|distro|none] [--rows 10]
         [--style blocks|braille|ascii] [--colors "#7aa2f7,#bb9af7"] [--gradient diagonal|horizontal|vertical|original]
         [--effect decode|scan|rain|glitch|typewriter|shimmer|wave|pulse|gif|none] [--seconds 1.6]
         [--layout box|tree|panel|lines|minimal] [--modules user,host,os,…]
  rice-studio fetch restore                 put your previous fastfetch config back
"""

def _opt(argv, name, default=None, cast=str):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            v = argv[i + 1]
            del argv[i:i + 2]
            return cast(v)
    return default

def _flag(argv, name):
    if name in argv:
        argv.remove(name)
        return True
    return False

def live_cmd(argv):
    from . import live
    s = live.load_settings()
    screen = _opt(argv, "--screen", None, lambda v: int(v) - 1)
    size = _opt(argv, "--size", None, int)
    for key, name, cast in (("fps", "--fps", int), ("auto", "--auto", int), ("color", "--color", str)):
        v = _opt(argv, name, None, cast)
        if v is not None:
            s[key] = v
    if _flag(argv, "--audio"):
        s["audio"] = True
    if not argv:
        print("Scenes:")
        for sid, name, desc in live.SCENES:
            print(f"  {sid:8} {desc}")
        media = live.media_library()
        if media:
            print("Your conversions:")
            for m in media:
                print(f"  {Path(m['dir']).name:24} {m['cols']}×{m['rows']} · {m['frames']} frame(s) · from {Path(m['source']).name}")
        print("\nrice-studio live NAME   to use one, or give a video file")
        return 0
    cmd = argv[0]
    if cmd == "install":
        changed = not (live.plugin_installed() and live.plugin_current())
        live.install_plugin()
        if changed and any(v.get("plugin") == live.PLUGIN_ID for v in live.current().values()):
            print("The live wallpaper is in use: restart Plasma to load the update "
                  "(systemctl --user restart plasma-plasmashell, or log out and back in).")
        return 0
    if cmd == "off":
        live.back_to_picture(lambda m: print("  " + m)); return 0
    preview = cmd == "preview"
    target = argv[1] if preview and len(argv) > 1 else cmd
    scenes = {sid for sid, _, _ in live.SCENES}
    media = {Path(m["dir"]).name: m for m in live.media_library()}
    media.update({m["name"]: m for m in live.media_library()})
    if target in scenes:
        kind, value = "scene", target
    elif target in media:
        kind, value = "anim", media[target]["anim"]
    elif os.path.isfile(os.path.expanduser(target)):
        kind, value = "video", os.path.abspath(os.path.expanduser(target))
    else:
        print(f"Unknown: {target}. Try: rice-studio live"); return 1
    if size is not None:
        s["media_size" if kind == "anim" else "size"] = size
    live.save_settings(s)
    if preview:
        if kind == "video":
            print("Videos play as they are; open the file in a video player to preview it"); return 1
        print(live.preview({"scene": value} if kind == "scene" else {"anim": value, "color": s["color"], "size": s["media_size"]})); return 0
    live.set_wallpaper(live.config_for(kind, value, s), screen=screen, log=lambda m: print("  " + m))
    return 0

def ascii_cmd(argv):
    from . import asciiart, live
    if not argv or argv[0] not in ("convert", "play"):
        print(HELP); return 2
    if argv[0] == "play":
        media = {Path(m["dir"]).name: m for m in live.media_library()}
        media.update({m["name"]: m for m in live.media_library()})
        m = media.get(" ".join(argv[1:]))
        if not m:
            print("No such conversion. Try: rice-studio live"); return 1
        asciiart.play_in_terminal(m["anim"]); return 0
    argv = argv[1:]
    name = _opt(argv, "--name")
    cols = _opt(argv, "--cols", None, int)
    fps = _opt(argv, "--fps", 12, int)
    secs = _opt(argv, "--seconds", 10, float)
    play = _flag(argv, "--play")
    if not argv:
        print("usage: rice-studio ascii convert FILE"); return 2
    info = live.convert(argv[0], name, cols, fps, secs, log=lambda m: print("  " + m))
    m = next(x for x in live.media_library() if x["created"] == info["created"] and x["source"] == info["source"])
    print(f"Use it with:  rice-studio live {Path(m['dir']).name}")
    if play:
        asciiart.play_in_terminal(m["anim"])
    return 0

def fetch_cmd(argv):
    from . import fetch
    s = fetch.load_settings()
    if not argv:
        ap = fetch.ANIM if fetch.is_applied() else fetch.write_files(s, fetch.preview_dir())
        os.execv(sys.executable, [sys.executable, rice_fetch_path(), "--anim", str(ap)])
    if argv[0] == "restore":
        fetch.restore_original(lambda m: print("  " + m)); return 0
    if argv[0] != "apply":
        print(HELP); return 2
    argv = argv[1:]
    L = s["logo"]
    logo = _opt(argv, "--logo")
    if logo:
        kind, _, val = logo.partition(":")
        L["source"] = kind
        if kind == "shape":
            L["shape"] = val or "orbit"
        elif kind == "text":
            L["text"] = val or "RICE"
        elif kind == "image":
            L["image"] = os.path.abspath(os.path.expanduser(val))
    for key, name, cast in (("rows", "--rows", int), ("style", "--style", str), ("gradient", "--gradient", str),
                            ("effect", "--effect", str), ("seconds", "--seconds", float), ("font", "--font", str)):
        v = _opt(argv, name, None, cast)
        if v is not None:
            L[key] = v
    cols = _opt(argv, "--colors")
    if cols:
        L["colors"] = [c.strip() if c.strip().startswith("#") else "#" + c.strip() for c in cols.split(",")]
    lay = _opt(argv, "--layout")
    if lay:
        s["info"]["style"] = lay
    mods = _opt(argv, "--modules")
    if mods:
        want = [m.strip() for m in mods.split(",")]
        by = {m["id"]: m for m in s["modules"]}
        s["modules"] = [dict(by[w], on=True) for w in want if w in by] + [dict(m, on=False) for m in s["modules"] if m["id"] not in want]
    fetch.apply(s, lambda m: print("  " + m))
    return 0

def rice_fetch_path():
    """The rice-fetch script: next to this package in the repo, or the installed one."""
    import shutil
    for p in (Path(__file__).resolve().parent.parent / "bin/rice-fetch", Path.home() / ".local/bin/rice-fetch"):
        if p.exists():
            return str(p)
    return shutil.which("rice-fetch") or "rice-fetch"

def main(cmd, argv):
    try:
        return {"live": live_cmd, "ascii": ascii_cmd, "fetch": fetch_cmd}[cmd](list(argv))
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(f"Problem: {e}")
        return 1
