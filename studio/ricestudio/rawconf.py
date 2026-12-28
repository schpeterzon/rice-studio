"""KDE's settings files line by line, and telling running programs about changes.

kreadconfig6 can't say "this was never set", and deleting a key with kwriteconfig6 leaves a marker that also hides the
distribution's default. Going back to how things were needs both, so here a setting is its raw lines, or None when it
is not in the file."""
import os, re, socket, tempfile, time
from contextlib import contextmanager
from pathlib import Path


class ReadOnly(OSError):
    """The file belongs to something else, for example a dotfiles manager that keeps it in a read-only place."""


# ---------------------------------------------------------------- reading
def _key(line):
    """The name of a setting, without flags and translations: "Action[$e]=x" is "Action". None for other lines."""
    s = line.strip()
    if not s or s.startswith("#"):
        return None
    return s.split("=", 1)[0].split("[", 1)[0].rstrip()

def _header(line):
    s = line.strip()
    return s.removesuffix("[$i]") if s.startswith("[") and s.endswith("]") else None

def _sections(text):
    """[[header line, "[Group]", lines]]; what comes before the first group has no header."""
    out = [[None, "", []]]
    for line in lines_of(text):
        h = _header(line)
        if h is None:
            out[-1][2].append(line)
        else:
            out.append([line, h, []])
    return out

def text_of(path):
    """What is in a file, "" when there is none. write_text() writes the same bytes again."""
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
            return f.read()
    except OSError:
        return ""

def lines_of(text):
    """The lines of a text. splitlines() would also split at control characters, which key bindings in a .zshrc can contain."""
    return text.removesuffix("\n").split("\n") if text else []

def read(path):
    """{"[Group][Subgroup]": {"key": [raw lines]}} (more than one line for translated values)."""
    out = {}
    for _, group, lines in _sections(text_of(path)):
        for line in lines:
            k = _key(line)
            if k is not None:
                out.setdefault(group, {}).setdefault(k, []).append(line)
    return out

def value(lines, default=""):
    """What a setting read by read() is set to."""
    for line in lines or []:
        if "=" in line and "[" not in line.split("=", 1)[0].replace("[$e]", ""):
            return unescape(line.split("=", 1)[1].strip())
    return default

def unescape(s):
    return re.sub(r"\\(x[0-9a-fA-F]{2}|.)", lambda m: chr(int(m[1][1:], 16)) if len(m[1]) == 3 else
                  {"s": " ", "t": "\t", "n": "\n", "r": "\r"}.get(m[1], m[1]), s)


# ---------------------------------------------------------------- writing
def write_text(path, text, mode=0o644):
    """Replace a file in one go. A link (dotfiles kept somewhere else) stays a link: the file behind it is replaced."""
    real = Path(os.path.realpath(path))
    try:
        real.parent.mkdir(parents=True, exist_ok=True)
        if real.exists():
            mode = real.stat().st_mode & 0o777
        fd, tmp = tempfile.mkstemp(dir=real.parent, prefix="." + real.name + ".")
    except OSError as e:
        raise ReadOnly(f"{real} can't be written: {e.strerror}")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, real)
    except OSError:
        os.unlink(tmp)
        raise

@contextmanager
def _locked(path, wait=2.0):
    """KDE's own lock file for a settings file, so a program that saves at this very moment doesn't undo the change."""
    lock, end, mine = os.path.realpath(path) + ".lock", time.time() + wait, False
    while not mine and time.time() < end:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            os.write(fd, f"{os.getpid()}\nrice-studio\n{socket.gethostname()}\n".encode())
            os.close(fd)
            mine = True
        except FileExistsError:
            try:
                os.kill(int(text_of(lock).split("\n")[0]), 0)
            except (ValueError, ProcessLookupError):     # left behind by a program that is gone
                try:
                    if time.time() - os.stat(lock).st_mtime > 1:
                        os.unlink(lock)
                except OSError:
                    pass
            except OSError:
                pass
            time.sleep(0.05)
        except OSError:
            break
    try:
        yield
    finally:
        if mine:
            try:
                os.unlink(lock)
            except OSError:
                pass

def edit(path, changes):
    """changes: {"[Group]": {"key": [raw lines] or None}}. Everything else in the file stays as it is.
    Returns the settings that really changed: {"[Group]": [keys]}."""
    with _locked(path):
        old = text_of(path)
        sections, changed = _sections(old), {}
        for group, keys in changes.items():
            mine = [s for s in sections if s[1] == group and (group or s is sections[0])]
            for key, want in keys.items():
                want = list(want or [])
                have = [line for s in mine for line in s[2] if _key(line) == key]
                if have == want:
                    continue
                changed.setdefault(group, []).append(key)
                for s in mine:
                    s[2] = [line for line in s[2] if _key(line) != key]
                if want and not mine:
                    mine = [[group, group, []]]
                    sections += mine
                if want:
                    lines = mine[0][2]
                    n = len(lines)
                    while n and not lines[n - 1].strip():
                        n -= 1
                    lines[n:n] = want
            if group in changed:     # a group with nothing left in it was not there before
                for s in mine:
                    if s[0] is not None and not any(line.strip() for line in s[2]):
                        s[0], s[2] = None, []
        if changed:
            text = ""
            for head, _, lines in sections:
                if head is not None:
                    text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + head + "\n"
                text += "".join(line + "\n" for line in lines)
            if text.strip() or os.path.islink(path):
                write_text(path, text, 0o600)
            else:                    # nothing left: there was no such file before
                Path(path).unlink(missing_ok=True)
    return changed


# ---------------------------------------------------------------- D-Bus
_connection = None

def bus():
    """The session bus. The connection is kept: without somebody holding on to it, it closes before a signal is sent."""
    global _connection
    if not _connection or _connection.is_closed():
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
        _connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    return _connection

def call(name, path, iface, method, sig=None, args=(), timeout=4000):
    """Call a D-Bus method and return the list of what it answers."""
    from gi.repository import Gio, GLib
    r = bus().call_sync(name, path, iface, method, GLib.Variant(sig, args) if sig else None, None,
                        Gio.DBusCallFlags.NONE, timeout, None)
    return r.unpack()

def signal(path, iface, name, sig=None, args=()):
    from gi.repository import GLib
    bus().emit_signal(None, path, iface, name, GLib.Variant(sig, args) if sig else None)

def notify(changed):
    """Tell running programs which settings changed, the way kwriteconfig6 --notify does.
    changed: {file name: {"[Group]": [keys]}}, as edit() returns it."""
    try:
        for name, groups in changed.items():
            what = {"\x1d".join(unescape(g) for g in re.findall(r"\[([^\]]*)\]", group)) or "<default>":
                    [k.encode() for k in keys] for group, keys in groups.items()}
            if what:
                signal("/" + re.sub(r"[^A-Za-z0-9_/]", "_", name), "org.kde.kconfig.notify", "ConfigChanged", "(a{saay})", (what,))
        bus().flush_sync(None)
    except Exception:       # no session bus: programs pick the settings up when they start
        pass
