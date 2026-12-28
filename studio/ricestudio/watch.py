"""Remembers how the desktop looked, so that there is a way back when something else changes it: a rice's installer, or
another global theme in System Settings.

STATE/last/      the desktop as it was last seen, in the format of a restore point
STATE/look.json  the look in use, when it came from outside or brought settings of its own (see Before)
"""
import copy, fcntl, json, os, shutil, sys, threading, time, uuid
from contextlib import contextmanager
from datetime import datetime, timedelta

from . import core, details, rawconf
from .core import APPLETSRC, BACKUPS, CFG, HOME, PLASMASHELLRC, STATE

LAST, LOOK, APPLYING, OFF = STATE / "last", STATE / "look.json", STATE / "applying", STATE / "watch-off"
QUIET = 60      # seconds without changes before the background check looks: an installer may still be busy
SETTLING = 15   # minutes after a new look came in which everything that changes still is a part of it


class Before:
    """What the desktop was like before the look in use: "own" is the restore point from back then, "after" the state
    right after the look came. What still is as in "after" belongs to the look and goes back when the look leaves."""
    def __init__(self, data):
        self.data = data
        self.name, self.family, self.after = data["name"], data.get("family"), data["after"]
        self.path = BACKUPS / data["own"]
        self.point = core.Preset(self.path)
        self.state, self.theme = self.point.data["system"], core.theme_of(self.point.data["desktop"])

    @classmethod
    def load(cls, data):
        try:
            return cls(data) if data else None
        except (OSError, ValueError, KeyError):     # that restore point was deleted
            return None

    def own_panels(self):
        """Do the panels or the desktop consist of the look's own widgets? They are of no use without it."""
        if not self.path:
            return False
        used = details.uses()
        brought = {w for k in ("widgets", "desktop") for w in used.get(k, "").split(",")} - {
            w for k in ("widgets", "desktop") for w in self.state["uses"].get(k, "").split(",")}
        return (self.path / "layout" / APPLETSRC.name).exists() and any(details.mentions(self.family, w) for w in brought)

def before():
    try:
        return Before.load(json.loads(LOOK.read_text()))
    except (OSError, ValueError):
        return None

def guess():
    """For a look with programs of its own that was there before Rice Studio could see it come: as if everything that
    carries its name had come with it. What it replaced is not known, so there KDE's defaults take over."""
    state = details.capture()
    family = (state["look"] or {}).get("family")
    if not details.has_programs(family):
        return None
    fonts = {n for n, files in details.font_files(state).items() if details.mentions(family, [str(f) for f in files])}
    b, now = Before.__new__(Before), core.theme_of(core.current_theme_state())
    b.name, b.family, b.path, b.point, b.after, b.state = state["look"]["name"], family, None, None, state, copy.deepcopy(state)
    b.data = {"name": b.name, "theme": now}
    for i, v in details.flat(state).items():
        if details.mentions(family, [i, v]) or i[0] == "key" and i[3] in details.FONTS and rawconf.value(v).split(",")[0] in fonts:
            details.put(b.state, i, None)
    for comp, actions in details.taken(state).items():
        for action in actions:
            del b.state["shortcuts"][comp][action]
    default = {"colorscheme": "BreezeLight", "accent": None, "icons": "breeze", "plasma_style": "default", "cursor": "breeze_cursors",
               "decoration": ["org.kde.breeze", "Breeze"]}
    b.theme = {k: default[k] if details.mentions(family, v) else v for k, v in now.items()}
    return b

def set_before(data):
    if data:
        tmp = LOOK.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(LOOK)
    else:
        LOOK.unlink(missing_ok=True)

def needed():
    """Restore points that are still the way back from a look: they are not cleaned up."""
    out = set()
    for f in [LOOK] + [p / "preset.json" for p in BACKUPS.iterdir()] + [LAST / "preset.json"]:
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        look = d if f == LOOK else d.get("look") or {}
        out |= {look.get("own"), look.get("from") if f == LOOK else None}
    return out - {None}


# ---------------------------------------------------------------- one at a time
_mutex, _held = threading.RLock(), []

@contextmanager
def _lock():
    with _mutex:
        f = None if _held else open(STATE / "lock", "w")
        if f:
            fcntl.flock(f, fcntl.LOCK_EX)
        _held.append(f)
        try:
            yield
        finally:
            _held.pop()
            if f:
                f.close()

@contextmanager
def applying(log=print):
    """For changes Rice Studio makes itself: what others did before that is noticed first, and afterwards the desktop is
    known as it is."""
    with _lock():
        if len(_held) > 1:      # a part of a bigger change
            yield
            return
        check(log)
        APPLYING.write_text(str(os.getpid()))
        try:
            yield
        finally:
            if remember():      # if not, the next check takes the desktop as it finds it
                APPLYING.unlink(missing_ok=True)


# ---------------------------------------------------------------- the desktop as it was last seen
def _files():
    names = list(details.NAMED) + [f for f, _ in details.OPEN] + details.FILES + details.SHELL + [
        "plasmarc", "starship.toml", "kitty/kitty.conf", "autostart", "systemd/user", "systemd/user/default.target.wants",
        "systemd/user/graphical-session.target.wants"]
    return [details.place(n) for n in dict.fromkeys(names)] + [APPLETSRC, PLASMASHELLRC, HOME / ".zshrc"]

def _stamps():
    out = {}
    for f in _files():
        try:
            s = f.stat()
            out[str(f)] = [s.st_mtime_ns, s.st_size, s.st_ino]
        except OSError:
            pass
    return out

def quiet(seconds=30):
    """Has nothing changed for a while? An installer may still be busy otherwise."""
    return time.time() - max((s[0] for s in _stamps().values()), default=0) / 1e9 >= seconds

def _plasma_runs():
    try:
        core.plasma_js("print(1)", timeout=5)
        return True
    except Exception:
        return False

def _last():
    try:
        p = core.Preset(LAST)
        return p if p.data.get("system") else None
    except (OSError, ValueError):
        return None

def _capture():
    """A copy of the desktop as it is now, which is not the last known one yet."""
    new = STATE / "last.new"
    shutil.rmtree(new, ignore_errors=True)
    stamps = _stamps()
    p = core.capture_current("Restore point", dest=new)
    p.data["stamps"] = stamps
    p.save()
    return p

def _keep(p):
    """From now on this is how the desktop was last seen."""
    _sign(p)
    shutil.rmtree(LAST, ignore_errors=True)
    os.replace(p.path, LAST)

def _sign(p):
    look = before()
    p.data.update(look=look and look.data, in_use=core.current_preset_id())
    p.save()

def remember():
    """The desktop is as Rice Studio left it. Returns False when that could not be written down."""
    try:
        if _plasma_runs():
            _keep(_capture())
            return True
    except Exception as e:      # what was applied still counts
        print(f"rice-studio: could not write down how the desktop looks now: {e!r}", file=sys.stderr)
    return False


# ---------------------------------------------------------------- noticing
def check(log=print, wait=False):
    """Has something else changed the look since it was last seen? Returns the name of the new look, or None. How it was
    before that becomes a restore point."""
    if wait:
        old = None
        for _ in range(10):     # not forever: there are widgets that save something all the time
            if old == (old := _stamps()):
                break
            time.sleep(QUIET)
    with _lock():
        if not _plasma_runs():
            return None
        old = _last()
        if old and old.data.get("stamps") == _stamps():
            return None
        new = _capture()
        found = None
        if old and not APPLYING.exists():       # it still exists when Rice Studio's own changes could not be written down
            found = _compare(old, new, log)
        APPLYING.unlink(missing_ok=True)
        _keep(new)
        return found

def _compare(old, new, log):
    a, b, now = old.data["system"], new.data["system"], before()
    if now and _left(now, b):
        log(f"{now.name} is gone, so your desktop is your own again")
        core.set_current(now.point.data.get("in_use"))
        set_before(None)
        return None
    if now and now.data.get("outside") and datetime.now() - datetime.fromisoformat(now.data["since"]) < timedelta(minutes=SETTLING):
        set_before(dict(now.data, name=details.look_name(b, now.name), family=(b["look"] or {}).get("family") or now.family,
                        after=b, theme=core.theme_of(new.data["desktop"])))
        return None
    changed = details.differences(details.flat(a), details.flat(b))
    if not _is_new_look(a, b):
        flat = details.flat(b)
        if now and any(details.mentions(now.family, [i, flat.get(i)]) for i in changed):
            set_before(dict(now.data, after=_merge(now.after, a, b)))       # the look itself changed something
        return None
    name = details.look_name(b, "a new look")
    point = _restore_point(old, f"Before {name}")
    set_before({"name": name, "family": (b["look"] or {}).get("family"), "since": datetime.now().isoformat(timespec="seconds"),
                "outside": True, "own": now.data["own"] if now else point.id, "from": point.id,
                "after": _merge(now.after, a, b) if now else b, "theme": core.theme_of(new.data["desktop"])})
    core.set_current(None)
    core.clean_restore_points()
    log(f"Something else set up a new look ({name}). Your desktop from before it is kept as a restore point")
    return name

def _is_new_look(a, b):
    """One changed part is somebody trying things out in System Settings. Another global theme, a desktop of its own or
    three parts at once are a new look."""
    was, now = a["uses"], b["uses"]
    changed = {k for k in was.keys() | now.keys() if was.get(k) != now.get(k)}
    kde = b["keys"]["kdeglobals"]["[KDE]"]
    if rawconf.value(kde.get("AutomaticLookAndFeel")).lower() == "true" and "global theme" in changed:
        own = {rawconf.value(kde.get(k), d) for k, d in (("DefaultLightLookAndFeel", "org.kde.breeze.desktop"),
                                                         ("DefaultDarkLookAndFeel", "org.kde.breezedark.desktop"))}
        if now.get("global theme") in own:      # KDE's own switch between day and night
            return False
    desktop = "desktop" in changed and any(not d.startswith("org.kde.") for d in now.get("desktop", "org.kde.").split(","))
    return "global theme" in changed or desktop or len(changed) >= 3

def _left(b, state):
    """Did the look go away without Rice Studio, for example with its own uninstaller?"""
    if not b.family:
        return b.state["uses"] == state["uses"]
    own, after, now = details.flat(b.state), details.flat(b.after), details.flat(state)
    brought = details.differences(own, after)
    still = [i for i in brought if now.get(i) == after.get(i)]
    return bool(brought) and len(still) * 5 <= len(brought) and b.state["uses"].get("desktop") == state["uses"].get("desktop")

def _merge(after, a, b):
    """The state b, except for what did not change between a and b: there "after" still counts. So what somebody changed by
    hand while the look was in use does not become part of the look."""
    out, old, flat = copy.deepcopy(b), details.flat(after), details.flat(b)
    for i in (old.keys() | flat.keys()) - details.differences(details.flat(a), flat):
        details.put(out, i, old.get(i))
    was, now, sc = a.get("shortcuts") or {}, b.get("shortcuts") or {}, after.get("shortcuts") or {}
    for comp in now if was and sc else []:
        for action, keys in now[comp].items():
            if details.same(was.get(comp, {}).get(action), keys) and action in sc.get(comp, {}):
                out["shortcuts"][comp][action] = sc[comp][action]
    return out

def _restore_point(p, reason):
    """The last known desktop as a restore point of its own."""
    now, new = datetime.now(), STATE / "point.new"      # under another name until it is complete
    shutil.rmtree(new, ignore_errors=True)
    shutil.copytree(p.path, new, symlinks=True)
    q = core.Preset(new)
    q.data.update(name="Restore point", description=reason, created=now.isoformat(timespec="seconds"), seen=q.data.get("created"))
    q.data.pop("stamps", None)
    q.save()
    dest = BACKUPS / (now.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4])
    os.replace(new, dest)
    return core.Preset(dest)

def after_apply(preset, parts, was, point):
    """Keep track of what the applied preset brought. was: before() until now, point: the restore point made just now."""
    if "system" not in parts:
        return
    if preset.is_backup:        # as it was back then, but for what did not come out the same
        look, state = Before.load(preset.data.get("look")), preset.data.get("system")
        set_before(look and {**look.data, "after": _merge(look.after, state, details.capture()) if state else look.after})
        return
    own, state, last = was.data["own"] if was else point and point.id, details.capture(), _last()
    a = last.data["system"] if last else state
    after = _merge(was.after if was else a, a, state)
    data = {"name": preset.name, "family": (state["look"] or {}).get("family"), "own": own, "from": point and point.id,
            "since": datetime.now().isoformat(timespec="seconds"), "outside": False, "preset": preset.id, "after": after,
            "theme": core.theme_of(core.current_theme_state())}
    brings = preset.data.get("system") or preset.data["desktop"].get("global_theme")
    now = Before.load(data) if own and brings else None
    set_before(data if now and details.differences(details.flat(now.state), details.flat(after)) else None)

def outside():
    """The look that came from outside, while it is in use; None otherwise."""
    b = before()
    return b if b and b.data.get("outside") else None

def keep():
    """The look from outside stays: don't ask about it again. One without a name of its own, like another global theme from
    System Settings, simply is the user's from now on."""
    with _lock():
        b = before()
        if b:
            _note(dict(b.data, seen=True) if b.family else None)

def saved(preset):
    """The desktop became a preset. When it was a look from outside, that is a preset like any other from now on."""
    with _lock():
        b = outside()
        if b:
            core.set_current(preset.id)
            _note(dict(b.data, outside=False, preset=preset.id))

def _note(data):
    set_before(data)
    last = _last()
    if last:
        _sign(last)


# ---------------------------------------------------------------- in the background
def set_up(launcher, on=None):
    """Let systemd run the check when settings files change. on=None: as chosen before, at first on."""
    if on is not None:
        OFF.unlink(missing_ok=True) if on else OFF.touch()
    units = core.UNIT_DIR
    path, service = units / "rice-studio-watch.path", units / "rice-studio-watch.service"
    if OFF.exists():
        if path.exists():
            core.run(["systemctl", "--user", "disable", "--now", path.name])
            core.run(["systemctl", "--user", "stop", service.name])     # a check that is still waiting
            path.unlink(missing_ok=True)
            service.unlink(missing_ok=True)
            core.run(["systemctl", "--user", "daemon-reload"])
        return False
    esc = lambda p: str(p).replace("%", "%%")
    files = [CFG / f for f in ("kdeglobals", "kwinrc", "plasmarc", "kcminputrc", "ksplashrc", "konsolerc", "kscreenlockerrc", "kitty/kitty.conf")]
    texts = {service: "[Unit]\nDescription=Rice Studio: remember how the desktop looks\n\n"
                      f"[Service]\nType=oneshot\nNice=10\nSuccessExitStatus=SIGTERM\nExecStart=\"{esc(launcher)}\" check --wait\n",
             path: "[Unit]\nDescription=Rice Studio: notice when something else changes the look\n\n[Path]\n"
                   + "".join(f"PathChanged={esc(f)}\n" for f in files + [APPLETSRC, HOME / ".zshrc"])
                   + "\n[Install]\nWantedBy=default.target\n"}
    if any(rawconf.text_of(f) != t for f, t in texts.items()):
        units.mkdir(parents=True, exist_ok=True)
        for f, t in texts.items():
            f.write_text(t)
        core.run(["systemctl", "--user", "daemon-reload"])
        core.run(["systemctl", "--user", "enable", "--now", path.name])
        core.run(["systemctl", "--user", "restart", path.name])
    return True
