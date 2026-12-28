"""What a look consists of besides colours, panels and the terminal: fonts, sounds, splash screen, app style, window
effects, shortcuts, and programs it keeps running in the background.

capture() reads it into a "state", which presets and restore points keep as "system":
  keys       {"kwinrc": {"[Plugins]": {"scaleEnabled": ["scaleEnabled=false"]}}}; None: known not to be set
  files      {"gtk-4.0/gtk.css": "<sha1>" or {"link": "<target>"} or None}; the contents are in system/files/
  programs   ["plectrum-band.service", "autostart/conky.desktop"]: start with the desktop and belong to the look
  gtk        name of the GTK theme
  uses       {"global theme": "org.kde.breezedark.desktop", …}: the parts in use
  look       {"name": "Plectrum", "family": "plectrum"}: what the parts installed in the home folder share, or None
  shortcuts  all global shortcuts, {"kwin": {"Overview": [268435543]}} (restore points)
  takes      only the shortcuts the look set for itself (presets)
  brings     ["share/plectrum", …]: files of the look that were copied into the preset's assets/ (presets)
  left_out   names of files that were too big for that (presets)
"""
import hashlib, json, os, re, shutil, stat
from functools import partial
from pathlib import Path

from . import core, rawconf
from .core import APPLETSRC, CFG, HOME, USER_SHARE

NAMED = {   # always recorded, also when they are not set
    "kdeglobals": {"[General]": "font fixed smallestReadableFont toolBarFont menuFont XftAntialias XftHintStyle XftSubPixel "
                                "TerminalApplication TerminalService accentColorFromWallpaper",
                   "[WM]": "activeFont",
                   "[KDE]": "LookAndFeelPackage widgetStyle AnimationDurationFactor contrast frameContrast ShowIconsInMenuItems "
                            "ShowIconsOnPushButtons AutomaticLookAndFeel DefaultLightLookAndFeel DefaultDarkLookAndFeel",
                   "[Sounds]": "Theme Enable",
                   "[Toolbar style]": "ToolButtonStyle ToolButtonStyleOtherToolbars"},
    "ksplashrc": {"[KSplash]": "Engine Theme"},
    "kcminputrc": {"[Mouse]": "cursorSize"},
    "konsolerc": {"[Desktop Entry]": "DefaultProfile"},
    "krunnerrc": {"[General]": "FreeFloating"},
    "mimeapps.list": {"[Default Applications]": "inode/directory"},
    "kscreenlockerrc": {"[Greeter]": "WallpaperPlugin"},
    "kwinrc": {"[org.kde.kdecoration2]": "BorderSize BorderSizeAuto ButtonsOnLeft ButtonsOnRight", "[TabBox]": "LayoutName",
               "[Windows]": "BorderlessMaximizedWindows"},
}
OPEN = [    # groups where any program can add its own settings
    ("kdeglobals", r"\[(Desktop|Dialog|MainToolbar|Panel|Small|Toolbar)Icons\]"),
    ("plasma_workspace.notifyrc", r"\[Event/(startkde|exitkde)\]"),
    ("kscreenlockerrc", r"\[Greeter\].+"),
    ("kwinrc", r"\[Plugins\]|\[(Effect|Script)-.+\]"),
]
FILES = ["kdedefaults/" + f for f in ("package", "kdeglobals", "kcminputrc", "kwinrc", "plasmarc", "ksplashrc", "kscreenlockerrc")] + [
    "gtk-3.0/gtk.css", "gtk-4.0/gtk.css", "gtk-4.0/gtk-dark.css", "Kvantum/kvantum.kvconfig", "breezerc", "auroraerc",
    "klassy/klassyrc", "darklyrc", "lightlyrc", "sierrabreezeenhancedrc", "fontconfig/fonts.conf", "kwinrulesrc"]
SHELL = ["fish/config.fish", "~/.bashrc"]       # some looks add a line here. Never part of a preset
# People also change these for reasons that have nothing to do with a look. They only go back when a look changed them.
PERSONAL = {("key", "mimeapps.list", "[Default Applications]", "inode/directory"), ("file", "kwinrulesrc"), *(("file", f) for f in SHELL),
            ("key", "kdeglobals", "[General]", "TerminalApplication"), ("key", "kdeglobals", "[General]", "TerminalService")}
FONTS = {"font", "fixed", "smallestReadableFont", "toolBarFont", "menuFont", "activeFont"}
KINDS = {   # part -> the setting that names it, and where one installed in the home folder is
    "global theme": (("kdeglobals", "[KDE]", "LookAndFeelPackage"), [USER_SHARE / "plasma/look-and-feel"]),
    "Plasma style": (("plasmarc", "[Theme]", "name"), [USER_SHARE / "plasma/desktoptheme"]),
    "colours": (("kdeglobals", "[General]", "ColorScheme"), [USER_SHARE / "color-schemes"]),
    "icons": (("kdeglobals", "[Icons]", "Theme"), [USER_SHARE / "icons", HOME / ".icons"]),
    "cursor": (("kcminputrc", "[Mouse]", "cursorTheme"), [HOME / ".icons", USER_SHARE / "icons"]),
    "window borders": (("kwinrc", "[org.kde.kdecoration2]", "theme"), [USER_SHARE / "aurorae/themes"]),
    "sounds": (("kdeglobals", "[Sounds]", "Theme"), [USER_SHARE / "sounds"]),
    "splash screen": (("ksplashrc", "[KSplash]", "Theme"), [USER_SHARE / "plasma/look-and-feel"]),
    "Konsole profile": (("konsolerc", "[Desktop Entry]", "DefaultProfile"), [USER_SHARE / "konsole"]),
    "Kvantum theme": (("Kvantum/kvantum.kvconfig", "[General]", "theme"), [CFG / "Kvantum"]),
}
WIDGETS, WALLPAPERS, EFFECTS, SCRIPTS = (USER_SHARE / "plasma/plasmoids", USER_SHARE / "plasma/wallpapers",
                                         USER_SHARE / "kwin/effects", USER_SHARE / "kwin/scripts")
GENERIC = set("""plasma breeze oxygen adwaita desktop theme themes cursor cursors icon icons panel panels widget widgets github
    gitlab codeberg default wallpaper wallpapers kwin aurorae kvantum konsole effect effects script scripts color colors colour
    colours dark light black white blue green grey gray purple orange pink yellow night classic modern style styles window windows
    border borders sound sounds splash profile global look feel linux gnome mocha latte round rounded sharp solid blur transparent
    standard small large left right with rice main user home project plasmoid luisbocanegra vinceliuice""".split())
# Programs that are only there for looks, whatever they are called in the look itself
DECORATIVE = re.compile(r"\b(conky|eww|ags|astal|quickshell|plank|latte-dock|cairo-dock|waybar|polybar|glava|cava|variety|mpvpaper|"
                        r"swww|hyprpaper|swaybg|linux-wallpaperengine|hidamari|komorebi|xwinwrap)\b", re.I)


# ---------------------------------------------------------------- reading
def _reader():
    """Reads one setting: from the user's own files, else what the global theme set as its default."""
    seen = {}
    def get(file, group, key):
        for f in (CFG / file, CFG / "kdedefaults" / file):
            if f not in seen:
                seen[f] = rawconf.read(f)
            lines = seen[f].get(group, {}).get(key)
            if lines is not None:
                return rawconf.value(lines)
        return ""
    return get

def place(name):
    """Where a file of FILES or SHELL is."""
    return HOME / name[2:] if name.startswith("~/") else CFG / name

def _sha(path):
    try:
        return hashlib.sha1(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None

def _file_state(path):
    if path.is_symlink():
        return {"link": os.readlink(path)}
    return _sha(path) if path.is_file() else None

def capture(dest=None):
    """The state of this desktop now. With a folder the contents of the files go there as well."""
    keys = {}
    for file, groups in NAMED.items():
        have = rawconf.read(CFG / file)
        for group, names in groups.items():
            keys.setdefault(file, {})[group] = {k: have.get(group, {}).get(k) for k in names.split()}
    for file, pattern in OPEN:
        for group, have in rawconf.read(CFG / file).items():
            if re.fullmatch(pattern, group):
                keys.setdefault(file, {}).setdefault(group, {}).update(have)
    files = {f: _file_state(place(f)) for f in FILES + SHELL}
    if dest:
        for f, what in files.items():
            if what and place(f).is_file():
                out = Path(dest) / "system/files" / f
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(place(f), out)
    from . import watch
    used, before = uses(), watch.before()
    look = _look(used)
    return {"keys": keys, "files": files, "gtk": gtk_theme(), "uses": used, "look": look, "shortcuts": shortcuts(),
            "programs": sorted(programs(look and look["family"], before and before.family))}

def flat(state):
    """A state as one dictionary: {("key", file, group, key), ("file", path), ("program", name) or ("gtk",): value}.
    Presets can come from anywhere, so anything that capture() would not record is left out."""
    keys, files = {*NAMED, *(f for f, _ in OPEN)}, {*FILES, *SHELL}
    out = {("key", f, g, k): v for f, groups in state.get("keys", {}).items() if f in keys for g, ks in groups.items() for k, v in ks.items()}
    out.update({("file", f): v for f, v in state.get("files", {}).items() if f in files})
    out.update({("program", p): True for p in state.get("programs", []) if re.fullmatch(r"(autostart/)?[^-/][^/]*", p)})
    if state.get("gtk"):
        out[("gtk",)] = state["gtk"]
    return out

def put(state, item, value):
    """Change one item (see flat) of a state."""
    if item[0] == "key":
        state["keys"].setdefault(item[1], {}).setdefault(item[2], {})[item[3]] = value
    elif item[0] == "file":
        state["files"][item[1]] = value
    elif item[0] == "program":
        state["programs"] = sorted(set(state["programs"]) - {item[1]} | ({item[1]} if value else set()))
    else:
        state["gtk"] = value or ""

def same(a, b):
    """Equal, apart from the order of keys and a closing semicolon. KDE writes those differently after a new login."""
    if isinstance(a, list) and isinstance(b, list):
        return sorted(a) == sorted(b)
    return a.rstrip(";") == b.rstrip(";") if isinstance(a, str) and isinstance(b, str) else a == b

def differences(a, b):
    """The items that are not the same in two flat states."""
    return {i for i in a.keys() | b.keys() if not same(a.get(i), b.get(i))}

def gtk_theme():
    try:
        return rawconf.call("org.kde.GtkConfig", "/GtkConfig", "org.kde.GtkConfig", "gtkTheme", timeout=1500)[0]
    except Exception:
        return ""


# ---------------------------------------------------------------- which look is this
def uses():
    """{part: name} of what the desktop is made of. Widgets, effects and so on are joined with commas."""
    get, out = _reader(), {}
    for kind, (setting, _) in KINDS.items():
        name = get(*setting)
        if name:
            out[kind] = name.removeprefix("__aurorae__svg__")
    if gtk := gtk_theme():
        out["GTK theme"] = gtk
    desks, walls, widgets = set(), set(), set()
    for group, keys in rawconf.read(APPLETSRC).items():
        val = lambda k: rawconf.value(keys.get(k))
        if re.fullmatch(r"\[Containments\]\[\d+\]", group):
            if core.is_desktop(val("location"), val("plugin")):
                desks.add(val("plugin"))
                walls.add(val("wallpaperplugin"))
        if val("plugin") and (WIDGETS / val("plugin")).exists():
            widgets.add(val("plugin"))
    plugins = rawconf.read(CFG / "kwinrc").get("[Plugins]", {})
    on = {k.removesuffix("Enabled") for k, v in plugins.items() if k.endswith("Enabled") and rawconf.value(v) == "true"}
    for kind, names in (("desktop", desks), ("wallpaper type", walls - {""}), ("widgets", widgets),
                        ("window effects", {n for n in on if (EFFECTS / n).exists()}),
                        ("window scripts", {n for n in on if (SCRIPTS / n).exists()})):
        if names:
            out[kind] = ",".join(sorted(names))
    return out

def _installed(used):
    """[(part, name, path)] of the parts in use that are installed in the home folder."""
    out = []
    folders = {k: f for k, (_, f) in KINDS.items()}
    folders.update({"GTK theme": [HOME / ".themes", USER_SHARE / "themes"], "desktop": [WIDGETS], "widgets": [WIDGETS],
                    "wallpaper type": [WALLPAPERS], "window effects": [EFFECTS], "window scripts": [SCRIPTS]})
    for kind, names in used.items():
        for name in names.split(","):
            for folder in folders.get(kind, []):
                p = folder / (name + ".colors" if kind == "colours" else name)
                if name and p.exists() and not name.startswith("dev.rice."):
                    out.append((kind, name, p))
                    break
    return out

def _words(name):
    return [w for w in re.split(r"[^A-Za-z0-9]+", name) if len(w) >= 4 and not w.isdigit() and w.lower() not in GENERIC]

def _look(used):
    """The name that the home-installed parts have in common: org.plectrum.clock, PlectrumNight and plectrum-panel
    are all Plectrum. None when there is no such name."""
    parts = _installed(used)
    kinds = {}
    for kind, name, _ in parts:
        for w in _words(name):
            kinds.setdefault(w.lower(), set())
    for w in kinds:
        kinds[w] = {kind for kind, name, _ in parts if any(x.lower().startswith(w) for x in _words(name))}
    best = max(kinds, key=lambda w: (len(kinds[w]), -len(w)), default=None)
    if not best or len(kinds[best]) < 2:
        return None
    name = next((n for k, n, _ in parts if k == "global theme" and best in n.lower()), None)
    title = core.global_themes().get(name, {}).get("name") if name else None
    if not title:
        spelled = [m[0] for _, n, _ in parts for m in [re.search(re.escape(best), n, re.I)] if m]
        title = next((s for s in spelled if s != s.lower()), best.capitalize())
    return {"name": title, "family": best}

def look_name(state, fallback="another look"):
    """What to call a look in a sentence."""
    if state.get("look"):
        return state["look"]["name"]
    theme = state.get("uses", {}).get("global theme")
    return core.global_themes().get(theme, {}).get("name") or fallback


# ---------------------------------------------------------------- programs that start with the desktop
def programs(*families):
    """{name: what is in its file} of the user's own services and autostart entries that belong to a look: they carry
    the name of one of the families, or only exist for looks (conky, eww…)."""
    found = {}
    units = CFG / "systemd/user"
    for folder in list(units.glob("*.wants")) + list(units.glob("*.requires")):
        for link in folder.iterdir():
            file = re.sub(r"@.*(\.\w+)$", r"@\1", link.name)
            own = next((d / file for d in (units, USER_SHARE / "systemd/user") if (d / file).is_file()), None)
            if own:
                found[link.name] = rawconf.text_of(own)
    for f in (CFG / "autostart").glob("*.desktop"):
        if rawconf.value(rawconf.read(f).get("[Desktop Entry]", {}).get("Hidden")).lower() != "true":
            found["autostart/" + f.name] = rawconf.text_of(f)
    return {n: t for n, t in found.items() if "rice-studio" not in n
            and (any(f and f in (n + t).lower() for f in families) or DECORATIVE.search(" ".join([n] + re.findall(r"^Exec(?:Start)?=.*$", t, re.M))))}

def program_title(name):
    return re.sub(r"^autostart/|\.(service|timer|path|socket|target|desktop)$", "", name)

def _switch(name, on, log):
    """Start or stop a background program, now and at the next login."""
    sysd = lambda *a: core.run(["systemctl", "--user", *a], timeout=60)
    if name.startswith("autostart/"):
        f = CFG / name
        if not f.exists():
            return
        rawconf.edit(f, {"[Desktop Entry]": {"Hidden": None if on else ["Hidden=true"]}})
        unit = "app-" + re.sub(r"[^A-Za-z0-9:_.]", lambda m: f"\\x{ord(m[0]):02x}", f.stem) + "@autostart.service"
        if on:
            sysd("daemon-reload")
        r = sysd("start" if on else "stop", unit)
    else:
        r = sysd("enable" if on else "disable", "--now", name)
    title = program_title(name)
    if r.returncode != 0 and on:
        log(f"Could not start {title}: {(r.stderr or r.stdout).strip()[:160]}")
    else:
        log(f"Started {title}, it runs in the background" if on else f"Stopped {title}")


# ---------------------------------------------------------------- global shortcuts
GA = ("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel")

def shortcuts():
    """{component: {action: [keys]}}, or {} when KDE's shortcut service does not answer."""
    out = {}
    try:
        for path in rawconf.call(*GA, "allComponents", timeout=2000)[0]:
            for i in rawconf.call(GA[0], path, "org.kde.kglobalaccel.Component", "allShortcutInfos", timeout=2000)[0]:
                out.setdefault(i[2], {})[i[0]] = [k for k in i[6] if k]
    except Exception:
        return {}
    return out

def _pairs(sc):
    return {(c, a): keys for c, actions in (sc or {}).items() for a, keys in actions.items()}

def _applets(file=APPLETSRC):
    """{number: plugin} of the widgets in a layout."""
    return {m[1]: rawconf.value(keys.get("plugin")) for group, keys in rawconf.read(file).items()
            for m in [re.fullmatch(r"\[Containments\](?:\[\d+\]\[Applets\])?\[(\d+)\]", group)] if m}

def _widget(action):
    m = re.fullmatch(r"activate widget (\d+)", action)
    return m and m[1]

def _unshared(want, state):
    """Two actions can't have the same key. One that something else had as well in that state, say a launcher that was there
    first, was never really the look's and stays where it is."""
    held = {k for p, keys in state.items() if p not in want for k in keys or []}
    return {p: keys and [k for k in keys if k not in held] for p, keys in want.items()}

def taken(state, before=None, layout=APPLETSRC):
    """The shortcuts a look set for itself: the ones of its widgets, and those that got new keys since before."""
    now, old, want, out = _pairs(state["shortcuts"]), _pairs(before), {}, {}
    applets, family = _applets(layout), state["look"] and state["look"]["family"]
    for (comp, action), keys in now.items():
        if _widget(action) and _widget(action) not in applets:
            continue        # of a panel that is not in this layout
        mine = family and family in applets.get(_widget(action) or "", "").lower()
        if keys and (mine or old and set(keys) - set(old.get((comp, action)) or [])):
            want[comp, action] = keys
    for (comp, action), keys in _unshared(want, now).items():
        if keys:
            out.setdefault(comp, {})[action] = keys
    return out

class Shortcuts:
    """Moves global shortcuts from one look to the other. A key that something else holds can't be given away, so the
    old holders let go first (before the panels change), and the new ones get their keys afterwards."""
    def __init__(self, want):
        self.want = want        # {(component, action): [keys] or None}

    def _set(self, pair, keys):
        try:
            if keys is None:
                rawconf.call(*GA, "unRegister", "(as)", ([*pair, "", ""],))
            else:
                rawconf.call(*GA, "setForeignShortcutKeys", "(asa(ai))", ([*pair, "", ""], [([k, 0, 0, 0],) for k in keys]))
        except Exception:
            pass

    def release(self):
        free = {k for keys in self.want.values() for k in keys or []}
        for pair, keys in _pairs(shortcuts()).items() if self.want else []:
            if pair in self.want and self.want[pair] is None:
                self._set(pair, None if _widget(pair[1]) else [])
                continue
            keep = [k for k in keys if (k in self.want[pair] if pair in self.want else k not in free)]
            if keep != keys:
                self._set(pair, keep)

    def give(self, log):
        now, applets, n = _pairs(shortcuts()) if self.want else {}, _applets(), 0
        for pair, keys in self.want.items():
            if keys is None or same(now.get(pair) or [], keys) or _widget(pair[1]) and _widget(pair[1]) not in applets:
                continue
            self._set(pair, keys)
            n += 1
        if n:
            log(f"Shortcuts: {n} changed")


# ---------------------------------------------------------------- what has to change
def _part(item):
    """The part of a preset that decides about this setting. Most belong to this module."""
    if item[0] == "key":
        _, file, group, key = item
        if file == "kscreenlockerrc" and "[org.kde.image]" in group and key in ("Image", "PreviewImage"):
            return "wallpaper"
        if file == "kwinrc" and (group == "[Effect-wobblywindows]" or (group, key) in (
                ("[Plugins]", "wobblywindowsEnabled"), ("[Plugins]", "translucencyEnabled"), ("[Effect-blur]", "BlurStrength"),
                ("[Plugins]", core.CORNERS_ID + "Enabled"), ("[Effect-translucency]", "MoveResize"))):
            return "terminal"
    return "shell" if item[0] == "file" and item[1] in SHELL else "system"

def _open(item):
    return item[0] == "program" or item[0] == "key" and item[3] not in NAMED.get(item[1], {}).get(item[2], "").split()

def mentions(family, what):
    return bool(family) and family in json.dumps(what).lower()

class Change:
    """The way from the look in use to a preset's: what the one brought leaves with it, what the other one saved comes.
    before is what the desktop was like before the look in use (see watch.Before), or None."""
    def __init__(self, preset, parts, before=None, exact=False):
        state = preset.data.get("system") or {}
        now, want, keys = flat(capture()), {}, {}
        if before:      # what was changed by hand since then stays
            own, after = flat(before.state), flat(before.after)
            for i in own.keys() | after.keys():
                if not same(now.get(i), own.get(i)) and (same(now.get(i), after.get(i)) or mentions(before.family, [i, now.get(i)])):
                    want[i] = own.get(i), before.path
            old, new, sc = _pairs(before.state.get("shortcuts")), _pairs(before.after.get("shortcuts")), _pairs(shortcuts())
            if old and new and sc:
                keys = _unshared({p: old.get(p) for p in old.keys() | new.keys()
                                  if not same(sc.get(p), old.get(p)) and same(sc.get(p), new.get(p))}, old)
        if state:
            mine = {i: v for i, v in flat(state).items() if _part(i) == "system" or exact and _part(i) == "shell"}
            if exact:       # a restore point: also without what came later. Personal settings only if its look had changed them
                was = preset_before(preset)
                own = flat(was.state) if was else mine
                mine = {i: v for i, v in mine.items() if i not in PERSONAL or not same(v, own.get(i))}
                mine.update({i: None for i in now if i not in mine and _open(i) and _part(i) == "system"})
                old, new = _pairs(was.state.get("shortcuts")) if was else {}, _pairs(state.get("shortcuts"))
                if old and new:
                    keys.update(_unshared({p: new.get(p) for p in old.keys() | new.keys() if not same(old.get(p), new.get(p))}, new))
            want.update({i: (v, preset.path) for i, v in mine.items()})
            keys.update(_pairs(state.get("takes")))
        self.want = {i: w for i, w in want.items() if _part(i) in parts and not same(w[0], now.get(i))}
        self.shortcuts = Shortcuts(keys if "system" in parts else {})

    def _files(self, gtk, log):
        """Whole files: the ones of GTK or all others. Returns what changed for tell()."""
        changed = {}
        for i, (v, folder) in self.want.items():
            path = place(i[1]) if i[0] == "file" else None
            if path and i[1].startswith("gtk-") == gtk and _file_state(path) != v:
                old = rawconf.read(path)
                try:
                    _put_file(path, v, Path(folder or "-") / "system/files" / i[1])
                except OSError as e:
                    log(f"Could not change {i[1]}: {e}")
                    continue
                new = rawconf.read(path)
                changed[i[1].removeprefix("kdedefaults/")] = {g: keys for g in old.keys() | new.keys() for keys in [
                    [k for k in old.get(g, {}).keys() | new.get(g, {}).keys() if old.get(g, {}).get(k) != new.get(g, {}).get(k)]] if keys}
        return changed

    def first(self, log):
        """Settings files. Programs of the look that leaves stop before anything else, so none of them changes it back."""
        for i, (v, _) in self.want.items():
            if i[0] == "program" and not v:
                _switch(i[1], False, log)
        edits, changed = {}, self._files(False, log)
        for i, (v, _) in self.want.items():
            if i[0] == "key":
                edits.setdefault(i[1], {}).setdefault(i[2], {})[i[3]] = v
        for file, groups in edits.items():
            try:
                done = rawconf.edit(CFG / file, groups)
            except OSError as e:
                log(f"Could not change {file}: {e}")
                continue
            for group, names in done.items():
                there = changed.setdefault(file, {}).setdefault(group, [])
                there += [k for k in names if k not in there]
        tell(changed)
        self.shortcuts.release()
        if changed:
            log(f"Fonts, sounds and the rest: {len(changed)} settings file(s) changed")

    def last(self, log):
        """What has to wait until panels and colours are in place: the files and the theme of GTK, which KDE changes on its
        own along with the colours, shortcuts of widgets, and the new look's programs."""
        self._files(True, log)
        gtk = self.want.get(("gtk",), (None,))[0]
        if gtk and gtk != gtk_theme():
            if any((d / gtk).exists() for d in [HOME / ".themes", USER_SHARE / "themes"] + [s / "themes" for s in core.SYS_SHARE]):
                try:
                    rawconf.call("org.kde.GtkConfig", "/GtkConfig", "org.kde.GtkConfig", "setGtkTheme", "(s)", (gtk,))
                    log(f"GTK theme: {gtk}")
                except Exception as e:
                    log(f"Could not set the GTK theme: {e}")
            else:
                log(f"Not installed: GTK theme {gtk}")
        self.shortcuts.give(log)
        for i, (v, _) in self.want.items():
            if i[0] == "program" and v:
                _switch(i[1], True, log)

def _put_file(path, what, content):
    if what is None:
        path.unlink(missing_ok=True)
    elif isinstance(what, dict) and (Path(path.parent, what["link"]).exists() or not content.exists()):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        path.symlink_to(what["link"])
    elif content.exists():
        if path.is_symlink():       # the other look's file: the link goes, not what it points at
            path.unlink()
        rawconf.write_text(path, rawconf.text_of(content))

def tell(changed):
    """Make running programs pick up changed settings. changed: {file: {"[Group]": [keys]}}."""
    if not changed:
        return
    rawconf.notify(changed)
    done = {k for groups in changed.get("kdeglobals", {}).values() for k in groups}
    try:
        if done & FONTS:
            rawconf.signal("/KDEPlatformTheme", "org.kde.KDEPlatformTheme", "refreshFonts")
        for what, keys in ((1, FONTS), (2, {"widgetStyle"}), (3, {"ToolButtonStyle", "ShowIconsInMenuItems", "ShowIconsOnPushButtons"})):
            if done & keys:
                rawconf.signal("/KGlobalSettings", "org.kde.KGlobalSettings", "notifyChange", "(ii)", (what, 0))
        rawconf.bus().flush_sync(None)
    except Exception:
        pass
    core.run([core.QDBUS, "org.kde.KWin", "/KWin", "reconfigure"])
    if "mimeapps.list" in changed:
        core.run(["kbuildsycoca6"], timeout=60)

def preset_before(preset):
    """For a restore point made while a look was in use: what it was like before that look."""
    from . import watch
    return watch.Before.load(preset.data.get("look"))


# ---------------------------------------------------------------- window effects
def _on_by_default():
    """{effect: whether it runs when the settings don't say} from the effects' own descriptions."""
    out = {}
    for base in core.SYS_SHARE + [USER_SHARE]:
        for f in list((base / "kwin/builtin-effects").glob("*.json")) + list((base / "kwin/effects").glob("*/metadata.json")):
            try:
                on = json.loads(f.read_text(errors="replace")).get("KPlugin", {}).get("EnabledByDefault", False)
            except (OSError, ValueError, AttributeError):
                continue
            out[f.stem if f.parent.name == "builtin-effects" else f.parent.name] = bool(on)
    return out

def sync_effects(log=print):
    """Load and unload window effects so that they match the settings: KWin itself only looks at them when it starts."""
    fx = ("org.kde.KWin", "/Effects")
    prop = lambda name: rawconf.call(*fx, "org.freedesktop.DBus.Properties", "Get", "(ss)", ("org.kde.kwin.Effects", name))[0]
    try:
        known, loaded = prop("listOfEffects"), set(prop("loadedEffects"))
    except Exception:
        return
    settings, default = rawconf.read(CFG / "kwinrc").get("[Plugins]", {}), _on_by_default()
    on, off = [], []
    for name in known:
        lines = settings.get(name + "Enabled")
        want = rawconf.value(lines).lower() == "true" if lines else default.get(name)
        if want is not None and want != (name in loaded):
            (on if want else off).append(name)
    done = []
    for names, method, word in ((off, "unloadEffect", "off"), (on, "loadEffect", "on")):
        for name in names:
            try:
                if rawconf.call(*fx, "org.kde.kwin.Effects", method, "(s)", (name,)) != (False,):   # False: can't run here
                    done.append(f"{name} {word}")
            except Exception:
                pass
    if done:
        log("Window effects: " + ", ".join(done))


# ---------------------------------------------------------------- saving a whole look
ROOTS = {"share": USER_SHARE, "config": CFG, "bin": HOME / ".local/bin", "icons": HOME / ".icons", "themes": HOME / ".themes",
         "fonts": HOME / ".fonts"}
SHARED = ["plasma/plasmoids", "plasma/look-and-feel", "plasma/desktoptheme", "plasma/wallpapers", "plasma/layout-templates",
          "kwin/effects", "kwin/scripts", "kwin/tabbox", "aurorae/themes", "color-schemes", "icons", "sounds", "konsole", "fonts",
          "wallpapers", "applications", "mime/packages", "themes", "systemd/user"]
THEME_PARTS = re.compile(r"((share/)?(icons|themes|fonts)|config/Kvantum|share/(aurorae/themes|color-schemes|konsole|mime/packages|sounds|"
                         r"wallpapers|plasma/(desktoptheme|layout-templates|look-and-feel)))/")
LIMIT = 500_000_000     # bytes a look may add to a preset
LEAVE_OUT = re.compile(r"__pycache__|\.git|node_modules|.*\.(pyc|log|lock|pid|sock|socket|tmp)", re.I)
SECRET = re.compile(r".*(token|secret|passw|credential|cookie).*(?<!\.qml)(?<!\.css)(?<!\.scss)(?<!\.js)(?<!\.py)(?<!\.svg)", re.I)

def _root(path):
    """"share/plectrum" for ~/.local/share/plectrum; None for places a preset can't put files."""
    for name, base in ROOTS.items():
        if base in path.parents:
            return f"{name}/{path.relative_to(base)}"
    return None

def _children(folder):
    try:
        return sorted(folder.iterdir())
    except OSError:
        return []

def has_programs(family):
    """Is this a look with a program of its own, not only a set of themes?"""
    return bool(family) and any(p.name.lower().startswith(family) for d in (USER_SHARE, CFG, ROOTS["bin"]) for p in _children(d))

def font_files(state):
    """{font: its files in the home folder} of the fonts in a state."""
    names = {rawconf.value(v).split(",")[0] for i, v in flat(state).items() if i[0] == "key" and i[3] in FONTS and v} - {""}
    listed = lambda n: core.run(["fc-list", ":family=" + n.replace("-", r"\-"), "file"]).stdout.splitlines()
    return {n: [Path(line.strip().rstrip(":")) for line in listed(n) if line.startswith(f"{HOME}/")] for n in sorted(names)}

def belongings(state):
    """The files in the home folder that a look needs: the parts in use, and for a look with its own programs everything
    that carries its name."""
    found = [p for _, _, p in _installed(state["uses"])]
    profile = state["uses"].get("Konsole profile")
    if profile:
        scheme = rawconf.value(rawconf.read(USER_SHARE / "konsole" / profile).get("[Appearance]", {}).get("ColorScheme"))
        found.append(USER_SHARE / "konsole" / f"{scheme}.colorscheme")
    found += [f for files in font_files(state).values() for f in files]
    family = state["look"] and state["look"]["family"]
    if has_programs(family):
        named = lambda folder: [p for p in _children(folder) if family in p.name.lower()]
        for folder in (USER_SHARE, CFG, ROOTS["bin"]):
            found += [p for p in _children(folder) if p.name.lower().startswith(family)]
        for folder in ([USER_SHARE / s for s in SHARED] + [ROOTS[r] for r in ("icons", "themes", "fonts")]
                       + [CFG / s for s in ("Kvantum", "systemd/user", "autostart")]):
            found += named(folder)
        found += [p for p in (USER_SHARE / "icons/hicolor").glob("*/*/*") if family in p.name.lower()]
    for name in state["programs"]:
        found.append(CFG / name if name.startswith("autostart/") else CFG / "systemd/user" / re.sub(r"@.*(\.\w+)$", r"@\1", name))
    out = []
    for p in dict.fromkeys(found):
        download = any(re.match(pattern, p.name) for pattern, _, _ in core.THEME_SOURCES)
        if p.exists() and _root(p) and not download and not any(o in p.parents for o in found if o != p and o.is_dir()):
            out.append(p)
    return out

def _is_package(folder):
    """A widget, an effect or a theme, which gets installed as a whole."""
    return any((folder / m).exists() for m in ("metadata.json", "metadata.desktop", "index.theme"))

def _skip(folder, names, package=False):
    """What a copy of a folder leaves out: caches, sockets and logs, and in a program's own folder what may be a password."""
    def odd(n):
        try:
            mode = os.lstat(os.path.join(folder, n)).st_mode
        except OSError:
            return True
        return not (stat.S_ISREG(mode) or stat.S_ISDIR(mode) or stat.S_ISLNK(mode))
    return {n for n in names if LEAVE_OUT.fullmatch(n) or not package and SECRET.fullmatch(n) or odd(n)}

def _size(path):
    if path.is_symlink() or path.is_file():
        return path.lstat().st_size
    return sum(os.lstat(os.path.join(d, f)).st_size for d, _, fs in os.walk(path) for f in fs)

def bundle(preset):
    """Copy a look's own files into the preset, so that it can come back after they were uninstalled."""
    state, room, left = preset.data["system"], LIMIT, []
    brings = []
    for p in sorted(belongings(state), key=_size):
        rel, size = _root(p), _size(p)
        if size > room:
            left.append(p.name)
            continue
        room -= size
        dst = preset.path / "assets" / rel
        try:
            if not os.path.lexists(dst):
                dst.parent.mkdir(parents=True, exist_ok=True)
                if p.is_dir() and not p.is_symlink():
                    shutil.copytree(p, dst, symlinks=True, ignore=partial(_skip, package=_is_package(p)))
                else:
                    shutil.copy2(p, dst, follow_symlinks=False)
            brings.append(rel)
        except OSError:
            left.append(p.name)
    state["brings"] = sorted(brings)
    if left:
        state["left_out"] = left

def _missing(preset):
    """{part of the look: (its copy in the preset, its place here, the files that are not there)}. What is there already
    stays as it is. Presets can come from anywhere, so a path that bundle() would not write is left out."""
    out = {}
    for rel in (preset.data.get("system") or {}).get("brings", []):
        root, _, name = rel.partition("/")
        src = preset.path / "assets" / rel
        if root not in ROOTS or not name or str(Path(rel)) != rel or ".." in Path(rel).parts or not os.path.lexists(src):
            continue
        dst = ROOTS[root] / name
        folder = src.is_dir() and not src.is_symlink()
        if os.path.lexists(dst) and (not folder or _is_package(src)):
            continue
        files = [(Path(d) / f).relative_to(src) for d, ds, fs in os.walk(src) for f in fs + [x for x in ds if (Path(d) / x).is_symlink()]] \
            if folder else [Path()]
        new = [f for f in files if not os.path.lexists(dst / f)]
        if new:
            out[rel] = src, dst, new
    return out

def install(preset, log):
    """Put the look's own files back where they are missing."""
    added = _missing(preset)
    if not added:
        return
    for src, dst, files in added.values():
        for f in files:
            (dst / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / f, dst / f, follow_symlinks=False)
    log(f"Installed what this look needs: {len(added)} program(s) and theme part(s) saved in the preset")
    if any("fonts/" in a for a in added):
        core.run(["fc-cache", "-f"], timeout=120)
    if any(a.startswith("share/mime") for a in added):
        core.run(["update-mime-database", str(USER_SHARE / "mime")], timeout=60)
    if any(a.startswith("share/applications") for a in added):
        core.run(["update-desktop-database", str(USER_SHARE / "applications")], timeout=60)
    if any("systemd/user" in a for a in added):
        core.run(["systemctl", "--user", "daemon-reload"])
    core.run(["kbuildsycoca6"], timeout=60)

def for_preset(preset, before=None):
    """Make the captured state of a new preset one that can also be used later and elsewhere: without personal settings,
    unless the look in use (see watch.Before) changed them, and with the look's own files."""
    state = preset.data["system"]
    own, now = flat(before.state) if before else {}, flat(state)
    for i in PERSONAL:
        if before and not same(own.get(i), now.get(i)) and i[1] not in SHELL:
            continue
        if i[0] == "file":
            state["files"].pop(i[1], None)
            (preset.path / "system/files" / i[1]).unlink(missing_ok=True)
        else:
            state["keys"].get(i[1], {}).get(i[2], {}).pop(i[3], None)
    state["takes"] = taken(state, before and before.state.get("shortcuts"), preset.path / "layout" / APPLETSRC.name)
    state.pop("shortcuts", None)
    bundle(preset)

def new_programs(preset):
    """The programs that applying this preset would install here, by name: all that is not a part of a theme."""
    out = set()
    for rel, (src, _, _) in _missing(preset).items():
        if THEME_PARTS.match(rel):
            continue
        try:
            name = json.loads((src / "metadata.json").read_text())["KPlugin"]["Name"]
        except (OSError, ValueError, KeyError, TypeError):
            name = program_title(src.name)
        out.add(" ".join(str(name).split())[:60])
    return sorted(out, key=str.lower)

def summary(state, folder=None):
    """[(what, value)] of the things worth showing before a preset is applied. folder: the preset's, which may have themes
    that are not installed here."""
    get = lambda f, g, k: rawconf.value(((state["keys"].get(f) or {}).get(g) or {}).get(k))
    font, used = get("kdeglobals", "[General]", "font").split(",")[:2], state.get("uses", {})
    sounds, splash = used.get("sounds"), used.get("splash screen")
    for base in [USER_SHARE] + core.SYS_SHARE + ([Path(folder) / "assets/share"] if folder else []):
        title = sounds and rawconf.value(rawconf.read(base / "sounds" / sounds / "index.theme").get("[Sound Theme]", {}).get("Name"))
        if title:
            sounds = title
            break
    out = [("Font", " ".join(font).strip()), ("Sounds", sounds), ("Splash screen", splash and core.plugin_name("look-and-feel", splash, folder)),
           ("App style", get("kdeglobals", "[KDE]", "widgetStyle"))]
    out = [(what, value or "KDE's default") for what, value in out]
    if state.get("programs"):
        out.append(("Runs in the background", ", ".join(program_title(p) for p in state["programs"])))
    return out
