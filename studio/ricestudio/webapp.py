"""The Rice Studio window. The page in web/ draws everything, this file gives it the desktop: presets, pictures and what the
buttons do. Where WebKitGTK is missing, app.py shows its own window instead."""
import copy, json, os, shutil, subprocess, sys, tempfile, threading, traceback
from datetime import datetime
from pathlib import Path

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

try:
    gi.require_version("WebKit", "6.0")
    from gi.repository import WebKit
except (ValueError, ImportError):
    WebKit = None

from . import core, details, fetch, lightdark, live, looks, palettes, render, update, watch, webdata

WEB = Path(__file__).with_name("web")
BACK = "#0b0d13"
TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".ttf": "font/ttf", ".woff2": "font/woff2",
         ".png": "image/png", ".svg": "image/svg+xml"}
# the page runs its own files only and can't reach the network
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; "
          "media-src 'self'; base-uri 'none'; form-action 'none'")


def available():
    return WebKit is not None and not os.environ.get("RICE_STUDIO_CLASSIC")


def install_hint():
    """The command that adds WebKitGTK, or None where the package name isn't known."""
    pkg = {"pacman": "webkitgtk-6.0", "dnf": "webkitgtk6.0", "ostree": "webkitgtk6.0", "apt-get": "gir1.2-webkit-6.0",
           "zypper": "typelib-1_0-WebKit-6_0"}.get(core.package_manager())
    cmd = {"pacman": "sudo pacman -S --needed", "dnf": "sudo dnf install", "ostree": "rpm-ostree install", "apt-get": "sudo apt install",
           "zypper": "sudo zypper install"}.get(core.package_manager())
    return f"{cmd} {pkg}" if pkg and cmd else None


def slow(fn):
    """Runs in a thread, the page waits for the answer. All others run on the main loop."""
    fn.slow = True
    return fn


class Problem(Exception):
    """Something to tell the user as it is."""


def distro():
    try:
        info = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    except OSError:
        return ""
    return info.get("ID", "").strip('"')


class Log:
    """Where core.apply() reports to: every message, and how far it is."""
    def __init__(self, win):
        self._win = win

    def __call__(self, message):
        self._win.push("log", str(message))

    def step(self, part, i, n):
        self._win.push("step", [part, i, n])


class Api:
    """Every method without an underscore can be called by the page with app.call("name", …)."""
    def __init__(self, win):
        self._win, self._busy = win, False

    def _preset(self, pid):
        for p in core.list_presets():
            if p.id == pid:
                return p
        raise Problem("That look isn't there any more")

    def _point(self, bid):
        for b in core.list_backups():
            if b.id == bid:
                return b
        raise Problem("That restore point isn't there any more")

    # -------------------------------------------------------- start
    @slow
    def start(self):
        core.ensure_builtins()
        v = update.installed() or {}
        return dict(webdata.home(), scenes=[list(s) for s in live.SCENES], colors=webdata.pairs(live.COLORS),
                    fetch=webdata.fetch_lists(), user=os.environ.get("USER") or "you", host=looks.host(),
                    parts=[[k, t, s] for k, (t, s) in core.PARTS.items()], screens=webdata.screen_list(),
                    version=update.short(v.get("commit")), branch=v.get("branch") or "", autoCheck=update.auto_check(),
                    watch=not watch.OFF.exists(), distro=distro(),
                    open=os.environ.get("RICE_STUDIO_OPEN") or "")

    @slow
    def home(self):
        return webdata.home()

    @slow
    def before_apply(self, pid):
        return webdata.before_apply(self._preset(pid))

    # -------------------------------------------------------- applying
    def _apply(self, preset, parts, restore_point=True):
        if self._busy:
            raise Problem("Another look is still being applied")
        self._busy = True
        try:
            errors = core.apply(preset, [p for p in core.PARTS if p in parts], Log(self._win), restore_point)
        finally:
            self._busy = False
        return {"errors": [str(e) for e in errors or []], "home": webdata.home(), "corners": webdata.corners()}

    @slow
    def apply(self, pid, parts):
        return self._apply(self._preset(pid), parts)

    @slow
    def undo(self):
        points = core.list_backups()
        if not points:
            raise Problem("There is no restore point to go back to")
        return self._apply(points[0], list(core.PARTS), restore_point=False)

    # -------------------------------------------------------- looks
    @slow
    def save_desktop(self, name):
        p = core.capture_current(name.strip() or "My setup")
        render.render_preview_png(p, p.path / "preview.png")
        return {"id": p.id, "text": core.saved_text(p), "home": webdata.home()}

    @slow
    def new_look(self, name):
        p = core.new_preset(core.default_preset(name.strip() or f"New look {datetime.now():%H%M}"))
        render.render_preview_png(p, p.path / "preview.png")
        return {"id": p.id, "home": webdata.home()}

    @slow
    def duplicate(self, pid):
        n = core.duplicate(self._preset(pid))
        return {"id": n.id, "name": n.name, "home": webdata.home()}

    @slow
    def rename(self, pid, name):
        p = self._preset(pid)
        if name.strip():
            p.data["name"] = name.strip()
            p.save()
        return webdata.home()

    @slow
    def delete(self, pid):
        core.delete(self._preset(pid))
        return webdata.home()

    def open_folder(self, pid):
        Gtk.FileLauncher.new(Gio.File.new_for_path(str(self._preset(pid).path))).launch(self._win, None, None)

    # -------------------------------------------------------- a look from outside
    @slow
    def check_look(self):
        if self._busy:
            return None
        still = watch.quiet()
        if still:
            watch.check(lambda m: None)
        return dict(webdata.home(), still=still)

    @slow
    def outside_look(self):
        """The desktop as it is now, for the picture of a look that isn't saved yet."""
        folder = Path(tempfile.mkdtemp(prefix="rice-now-"))
        try:
            p = core.capture_current("Your desktop", dest=folder / "now")
            return webdata.look(p)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    @slow
    def outside_keep(self):
        watch.keep()
        return webdata.home()

    @slow
    def outside_back(self):
        o = watch.outside()
        if not o:
            raise Problem("Your desktop is back already")
        f = o.data.get("from")
        return self._apply(core.Preset(core.BACKUPS / f) if f and (core.BACKUPS / f).exists() else o.point, list(core.PARTS))

    # -------------------------------------------------------- restore points
    @slow
    def points(self):
        return webdata.points()

    @slow
    def point_look(self, bid):
        return webdata.point_look(self._point(bid))

    @slow
    def restore(self, bid):
        return dict(self._apply(self._point(bid), list(core.PARTS)), points=webdata.points())

    @slow
    def point_keep(self, bid, on):
        b = self._point(bid)
        b.data["keep"] = bool(on)
        b.save()
        return webdata.points()

    @slow
    def point_now(self):
        core.make_restore_point("Saved by you")
        return webdata.points()

    @slow
    def point_save(self, bid, name=None):
        b = self._point(bid)
        n = core.duplicate(b, (name or "").strip() or f"Restored {datetime.fromisoformat(b.data['created']):%b %d %H:%M}")
        render.render_preview_png(n, n.path / "preview.png")
        return {"id": n.id, "name": n.name, "home": webdata.home()}

    @slow
    def point_delete(self, bid):
        core.delete(self._point(bid))
        return webdata.points()

    @slow
    def watch_set(self, on):
        watch.set_up(core.launcher_path(), bool(on))
        return webdata.points()

    # -------------------------------------------------------- schedule
    @slow
    def schedule(self):
        return webdata.schedule()

    @slow
    def schedule_save(self, s):
        ids = {p.id: p.data.get("builtin") or p.id for p in core.list_presets()}
        slots = [{"time": datetime.strptime(x["time"], "%H:%M").strftime("%H:%M"), "preset": ids[x["preset"]]} for x in s["slots"]
                 if x["preset"] in ids]
        due = core.save_schedule({"enabled": bool(s["enabled"]), "slots": sorted(slots, key=lambda x: x["time"])}, core.launcher_path())
        p = core.preset_by_builtin_or_id(due) if due else None
        return {"due": p.id if p and p.id != core.current_preset_id() else None}

    @slow
    def schedule_now(self):
        """The change also counts for this moment: switch now. The service may be busy with an earlier choice, and
        starting it then only waits for that one, so look again afterwards."""
        if self._busy:
            raise Problem("Another look is still being applied")
        self._busy = True
        try:
            for _ in range(3):
                core.start_scheduled(wait=True)
                ref = core.scheduled_preset()
                p = core.preset_by_builtin_or_id(ref) if ref else None
                if not p or p.id == core.current_preset_id() or watch.outside():
                    break
        finally:
            self._busy = False
        return webdata.home()

    # -------------------------------------------------------- live wallpaper
    @slow
    def live(self):
        return webdata.live_page()

    @slow
    def live_settings(self, s):
        live.save_settings(dict(live.load_settings(), **s))

    @slow
    def live_use(self, kind, value, s, screen=None):
        now = dict(live.load_settings(), **s)
        live.save_settings(now)
        if kind == "anim":
            value = next((m["anim"] for m in live.media_library() if m["dir"] == value), None)
            if not value:
                raise Problem("That animation isn't there any more")
        live.set_wallpaper(live.config_for(kind, value, now), screen, lambda m: self._win.push("log", str(m)))
        return webdata.live_page()

    @slow
    def live_off(self):
        said = []
        live.back_to_picture(said.append)
        return dict(webdata.live_page(), said=said[-1] if said else "")

    @slow
    def live_convert(self, path, name, cols, fps, seconds):
        old = {m["dir"] for m in live.media_library()}
        live.convert(path, name or None, int(cols) if cols else None, int(fps), float(seconds), lambda m: self._win.push("convert", str(m)))
        return dict(webdata.live_page(), made=next((m["dir"] for m in live.media_library() if m["dir"] not in old), ""))

    @slow
    def live_delete(self, folder):
        for m in live.media_library():
            if m["dir"] == folder:
                live.delete_media(m)
        return webdata.live_page()

    @slow
    def live_frames(self, folder):
        """A converted animation, for the engine in the page."""
        m = next((m for m in live.media_library() if m["dir"] == folder), None)
        if not m:
            return None
        live.refine(folder)
        return Path(m["anim"]).read_text()

    # -------------------------------------------------------- fetch
    def _fetch_colors(self):
        used = next((p for p in core.list_presets() if p.id == core.current_preset_id()), None)
        return (used.data["terminal"].get("colors") if used else None) or palettes.palette_copy("night"), used

    def _fetch_page(self, s):
        colors, used = self._fetch_colors()
        t = used.data["terminal"] if used else {}
        return {"s": s, "look": used.id if used else None, "marks": webdata.fetch_marks(s), "preview": webdata.fetch_preview(s, colors, f"{t.get('font', 'Fira Code')} ({t.get('size', 12.5):g}pt)"),
                "applied": fetch.is_applied(), "original": fetch.ORIGINAL.exists() or fetch.is_applied(), "start": fetch.start_mode()}

    @slow
    def fetch(self):
        return self._fetch_page(fetch.load_settings())

    @slow
    def fetch_gallery(self, kind, s, colors=None):
        """Small pictures of everything ready-made, each with the user's other settings."""
        return webdata.fetch_gallery(kind, fetch.merged(s), colors or self._fetch_colors()[0])

    @slow
    def fetch_change(self, s, kind=None, key=None):
        s = fetch.merged(s)
        if kind:
            {"theme": looks.use_theme, "logo": looks.use_logo, "font": looks.use_font}[kind](s, key)
        return self._fetch_page(s)

    @slow
    def fetch_apply(self, s):
        fetch.apply(dict(fetch.merged(s), start=fetch.start_mode()), log=lambda m: None)
        return self._fetch_page(fetch.load_settings())

    @slow
    def fetch_original(self):
        fetch.restore_original(log=lambda m: None)
        return self._fetch_page(fetch.load_settings())

    @slow
    def fetch_start(self, mode):
        if mode in fetch.START:
            fetch.set_start(mode, log=lambda m: None)
        return fetch.start_mode()

    @slow
    def fetch_terminal(self, s):
        anim = fetch.write_files(fetch.merged(s), fetch.preview_dir())
        from .cli_ascii import rice_fetch_path
        cmd = " ".join(GLib.shell_quote(x) for x in (sys.executable, rice_fetch_path(), "--anim", str(anim)))
        self._terminal(f"clear; {cmd}; printf '\\nPress Enter to close '; read -r _")

    def _terminal(self, command):
        for t, args in (("kitty", ["kitty", *(f"--override={x}" for x in ("remember_window_size=no", "initial_window_width=112c", "initial_window_height=32c"))]), ("konsole", ["konsole", "-e"]), ("xterm", ["xterm", "-e"])):
            if shutil.which(t):
                subprocess.Popen([*args, "sh", "-c", command], start_new_session=True)
                return
        raise Problem("No terminal found (kitty, Konsole or xterm)")

    # -------------------------------------------------------- editor
    @slow
    def edit_open(self, pid):
        p = self._preset(pid)
        f = p.data.get("fetch") or {}
        if f.get("logo") and f.get("mode") != "raw":      # older presets lack newer settings
            looks.set_fetch(p.data, looks.fetch_of(p.data))
        return {"data": p.data, "look": webdata.look(p), "ed": webdata.editor(p), "choices": webdata.choices(), "walls": webdata.walls(),
                "corners": webdata.corners()}

    def _edited(self, pid, data, **more):
        w = webdata.copy_of(self._preset(pid), data)
        target = more.pop("target", None)
        screen = next((s for s in core.screens() if str(s["i"]) == target), None)
        return dict(more, data=w.data, look=webdata.look(w, screen, target == "lock"), ed=webdata.editor(w))

    @slow
    def edit_draw(self, pid, data, target=None):
        return self._edited(pid, data, target=target)

    @slow
    def edit_do(self, pid, data, what, value=None, target=None):
        """Changes that touch more than one setting."""
        d = data["desktop"]
        if what == "look":
            looks.use_look(data, value)
        elif what == "mode":
            if not lightdark.switch(d, value):
                raise Problem(f"No {value} colour scheme is installed")
        elif what == "theme":
            d["global_theme"] = value
            if value:
                d.update(core.global_theme_defaults(value))
            else:
                d["global_layout"] = False
        elif what == "palette":
            data["terminal"]["colors"] = palettes.palette_copy(value)
        elif what == "generated":
            part = data[value]
            part["mode"] = "generated"
            if value == "terminal":
                part.setdefault("colors", palettes.palette_copy("night"))
            elif value == "fetch":
                looks.set_fetch(data, looks.fetch_of(data))
        elif what == "fetch-on":
            looks.set_fetch(data, fetch.load_settings())
        elif what == "fetch-off":
            data.pop("fetch", None)
        elif what in ("theme-fetch", "logo", "font"):
            s = looks.fetch_of(data)
            {"theme-fetch": looks.use_theme, "logo": looks.use_logo, "font": looks.use_font}[what](s, value)
            looks.set_fetch(data, s)
        elif what == "system-take":
            data["system"] = details.capture()
        elif what == "system-drop":
            data.pop("system", None)
        elif what == "panels-drop":
            data["layout"] = {"captured": False, "kwin": False}
        else:
            raise Problem(f"Unknown change: {what}")
        return self._edited(pid, data, target=target)

    @slow
    def edit_panels(self, pid, data):
        """The panels are files. They go into the preset right away, like the button says."""
        p = self._preset(pid)
        core.capture_layout(p.path)
        data.setdefault("layout", {}).update(captured=True, captured_at=datetime.now().isoformat(timespec="seconds"))
        data["desktop"]["global_layout"], data["screens"] = False, core.screens()
        return self._edited(pid, data)

    @slow
    def edit_save(self, pid, data, system=False):
        """system: the fonts, sounds and the rest were taken from the desktop again."""
        p = self._preset(pid)
        name = p.data.get("name")
        p.data = dict(copy.deepcopy(data), name=data.get("name") or name)
        if system or not p.data.get("system"):
            shutil.rmtree(p.path / "system", ignore_errors=True)
        if system and p.data.get("system"):
            p.data["system"] = details.capture(p.path)
            details.for_preset(p, watch.before())
        if not (p.data.get("layout") or {}).get("captured"):
            shutil.rmtree(p.path / "layout", ignore_errors=True)
        p.save()
        render.render_preview_png(p, p.path / "preview.png")
        return webdata.home()

    # -------------------------------------------------------- rounded corners, updates
    @slow
    def corners(self):
        return webdata.corners()

    def corners_get(self):
        cmd = f"{GLib.shell_quote(str(core.launcher_path()))} corners --yes; echo; printf 'Press Enter to close '; read -r _"
        self._terminal(cmd)

    @slow
    def update_check(self):
        i = update.check()
        self._update = i
        return {"available": bool(i.get("available")), "changes": [str(c) for c in i.get("changes") or []][:12],
                "current": update.short(i.get("current")), "latest": update.short(i.get("latest")), "branch": i.get("branch") or ""}

    @slow
    def update_apply(self):
        out = update.apply(self._update, log=lambda m: self._win.push("log", str(m)))
        return {"plasma": bool(update.needs_plasma_restart(out or ""))}

    def update_auto(self, on):
        update.set_auto_check(bool(on))

    def restart(self):
        app = self._win.get_application()
        app.restart = True
        app.quit()

    # -------------------------------------------------------- the window and the desktop
    def win(self, what):
        w = self._win
        if what == "min":
            w.minimize()
        elif what == "max":
            w.unmaximize() if w.is_maximized() else w.maximize()
        elif what == "close":
            w.close()
        elif what == "move":
            w.move_now()

    def dirty(self, on):
        self._win.unsaved = bool(on)

    def close_now(self):
        self._win.unsaved = False
        self._win.close()

    def copy_text(self, text):
        self._win.get_clipboard().set(str(text))

    def open_link(self, url):
        if url in (core.CORNERS_URL, core.PROJECT_URL):      # only these
            Gtk.UriLauncher.new(url).launch(self._win, None, None)

    def pick_file(self, kind):
        """Answers later: the path the user chose, with a picture of it, or None."""
        names, title = {
            "picture": (("image/png", "image/jpeg", "image/webp"), "Choose a wallpaper"),
            "logo": (("image/png", "image/jpeg", "image/webp", "image/gif"), "Choose a picture or GIF"),
            "font": (("font/ttf", "font/otf", "font/collection"), "Choose a font file"),
            "media": (("image/*", "video/*"), "Choose a picture, GIF or video"),
            "video": (("video/*",), "Choose a video")}[kind]
        dlg, flt, store = Gtk.FileDialog(title=title), Gtk.FileFilter(), Gio.ListStore.new(Gtk.FileFilter)
        flt.set_name(title.split(" ", 2)[-1].capitalize())
        for m in names:
            flt.add_mime_type(m)
        store.append(flt)
        dlg.set_filters(store)

        def ask(answer):
            def done(d, res):
                try:
                    path = d.open_finish(res).get_path()
                except GLib.Error:
                    path = None
                answer({"path": path, "name": Path(path).name, "pic": webdata.picture(path)} if path else None)
            dlg.open(self._win, None, done)
        return ask


_registered = False


def register_scheme():
    """rice://app/ serves the page's own files, and pictures that webdata handed out a token for."""
    global _registered
    if _registered:
        return
    _registered = True
    ctx = WebKit.WebContext.get_default()
    ctx.get_security_manager().register_uri_scheme_as_secure("rice")
    ctx.get_security_manager().register_uri_scheme_as_cors_enabled("rice")
    ctx.register_uri_scheme("rice", serve)


def serve(req):
    path, _, query = (req.get_uri()[len("rice://app/"):]).partition("?")
    path = GLib.uri_unescape_string(path, None) or ""

    def answer(data, kind, err=None):
        if err or data is None:
            req.finish_error(GLib.Error(str(err or "not found"), "rice", 404))
            return False
        res = WebKit.URISchemeResponse.new(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(data)), len(data))
        res.set_content_type(kind)
        head = Soup_headers()
        if head:
            head.append("Content-Security-Policy", POLICY)
            head.append("Access-Control-Allow-Origin", "rice://app")
            res.set_http_headers(head)
        req.finish_with_response(res)
        return False

    if path.startswith("img/"):
        file = webdata.PICTURES.get(path[4:])
        try:
            width = max(16, min(3840, int(query.partition("w=")[2] or 1280)))
        except ValueError:
            width = 1280

        def work():
            try:
                small = core.thumbnail(file, width) if file else None
                data, err = Path(small).read_bytes() if small else None, None
            except Exception as e:
                data, err = None, e
            GLib.idle_add(answer, data, "image/png", err)
        threading.Thread(target=work, daemon=True).start()
        return
    f = (WEB / (path or "index.html")).resolve()
    ok = f.is_relative_to(WEB.resolve()) and f.is_file() and f.suffix in TYPES
    answer(f.read_bytes() if ok else None, TYPES.get(f.suffix, ""))


def Soup_headers():
    try:
        gi.require_version("Soup", "3.0")
        from gi.repository import Soup
        return Soup.MessageHeaders.new(Soup.MessageHeadersType.RESPONSE)
    except (ValueError, ImportError):
        return None     # index.html carries the same policy


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Rice Studio", default_width=1440, default_height=900)
        self.set_size_request(380, 560)
        self.unsaved, self._press, self._ready = False, None, False
        register_scheme()
        self.api = Api(self)
        manager = WebKit.UserContentManager()
        manager.connect("script-message-received::rice", self._message)
        manager.register_script_message_handler("rice", None)
        self.view = WebKit.WebView(user_content_manager=manager)
        s = self.view.get_settings()
        s.set_hardware_acceleration_policy(WebKit.HardwareAccelerationPolicy.ALWAYS)
        s.set_enable_developer_extras(bool(os.environ.get("RICE_STUDIO_DEBUG")))
        s.set_enable_write_console_messages_to_stdout(bool(os.environ.get("RICE_STUDIO_DEBUG")))
        s.set_enable_back_forward_navigation_gestures(False)
        color = Gdk.RGBA()
        color.parse(BACK)
        self.view.set_background_color(color)
        self.view.connect("decide-policy", self._policy)
        self.view.connect("context-menu", lambda *_: not os.environ.get("RICE_STUDIO_DEBUG"))
        self.view.connect("web-process-terminated", self._died)
        click = Gtk.GestureClick(button=1, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        click.connect("pressed", self._pressed)
        self.view.add_controller(click)
        self.set_content(self.view)
        self.connect("notify::is-active", lambda *_: self.is_active() and self.push("focus"))
        self.connect("notify::maximized", lambda *_: self.push("maximized", self.is_maximized()))
        self.connect("close-request", self._close)
        self.view.load_uri("rice://app/index.html")
        if not os.environ.get("RICE_STUDIO_SHOT"):
            threading.Thread(target=lambda: watch.set_up(core.launcher_path()), daemon=True).start()
        else:
            GLib.timeout_add(int(os.environ.get("RICE_STUDIO_SHOT_WAIT", 4500)), self._shot)

    # -------------------------------------------------------- messages
    def push(self, event, value=None):
        """From any thread: tell the page something."""
        if self._ready:     # before its first question the page isn't there yet
            GLib.idle_add(self._run, f"rice.push({json.dumps(event)},{json.dumps(value)})")

    def _run(self, js):
        self.view.evaluate_javascript(js, -1, None, None, None, None)
        return False

    def _message(self, _manager, value):
        self._ready = True
        msg = json.loads(value.to_string())
        name, args = msg["name"], msg.get("args") or []
        fn = None if name.startswith("_") else getattr(Api, name, None)

        def reply(res, err=None):
            if err:
                if not isinstance(err, Problem):
                    traceback.print_exception(err)
                err = str(err) if isinstance(err, (Problem, OSError, RuntimeError, update.UpdateError)) else f"Something went wrong.\n{type(err).__name__}: {err}"
            return self._run(f"rice.reply({int(msg['id'])},{json.dumps(res)},{json.dumps(err)})")

        def work():
            try:
                res, err = fn(self.api, *args), None
            except Exception as e:
                res, err = None, e
            GLib.idle_add(reply, res, err)
        if not fn:
            reply(None, Problem(f"Unknown request: {name}"))
        elif getattr(fn, "slow", False):
            threading.Thread(target=work, daemon=True).start()
        else:
            try:
                res = fn(self.api, *args)
                res(reply) if callable(res) else reply(res)
            except Exception as e:
                reply(None, e)

    def _policy(self, _view, decision, kind):
        if kind == WebKit.PolicyDecisionType.RESPONSE:
            return False
        if not decision.get_navigation_action().get_request().get_uri().startswith("rice://app/"):
            decision.ignore()
            return True
        return False

    def _died(self, _view, reason):
        print("rice-studio: the page stopped:", reason.value_nick, file=sys.stderr)
        self.view.reload()

    # -------------------------------------------------------- moving and closing
    def _pressed(self, gesture, _n, x, y):
        self._press = gesture.get_current_event(), x, y

    def move_now(self):
        """The page says that the last press was on an empty part of the top edge."""
        if not self._press or not self._press[0]:
            return
        event, x, y = self._press
        spot = self.view.translate_coordinates(self, x, y) or (x, y)
        self.get_surface().begin_move(event.get_device(), Gdk.BUTTON_PRIMARY, *spot, event.get_time())

    def _close(self, *_):
        if self.unsaved:
            self.push("closing")
            return True
        return False

    def _shot(self):
        def done(view, res):
            view.get_snapshot_finish(res).save_to_png(os.environ["RICE_STUDIO_SHOT"])
            self.get_application().quit()
        self.view.get_snapshot(WebKit.SnapshotRegion.VISIBLE, WebKit.SnapshotOptions.NONE, None, done)
        return False
