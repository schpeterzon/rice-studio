"""Rice Studio tabs: Live wallpaper (animated ASCII wallpapers) and Fetch (fastfetch logo + info lines)."""
import copy, json, os, re, shutil, subprocess, sys, threading
from pathlib import Path

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

from . import asciiart, core, fetch, live, looks, render

CSS = """
.fetch-preview { font-family: "Fira Code", "Symbols Nerd Font Mono", monospace; font-size: 9.5pt;
                 line-height: 0.92; color: #c0caf5; background: #101116; border-radius: 14px; padding: 18px 20px; }
.media-thumb { border-radius: 8px; background: #000; }
"""

def bg(fn, done=None):
    def work():
        try:
            res, err = fn(), None
        except Exception as e:
            res, err = None, e
        if done:
            GLib.idle_add(lambda: (done(res, err), False)[1])
    threading.Thread(target=work, daemon=True).start()

def rgba(h):
    c = Gdk.RGBA()
    c.parse(h or "#000000")
    return c

def rgba_hex(c):
    return "#{:02x}{:02x}{:02x}".format(int(c.red * 255), int(c.green * 255), int(c.blue * 255))

def button(label=None, icon=None, tooltip=None, cb=None, css=()):
    b = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text=tooltip)
    if label and icon:
        b.set_child(Adw.ButtonContent(icon_name=icon, label=label))
    elif icon:
        b.set_icon_name(icon)
    else:
        b.set_label(label)
    for c in css:
        b.add_css_class(c)
    if cb:
        b.connect("clicked", lambda *_: cb())
    return b

def combo(group, title, items, current, on_change, subtitle=None):
    """items: dict or list of (value, label)."""
    items = list(items.items()) if isinstance(items, dict) else list(items)
    row = Adw.ComboRow(title=title, subtitle=subtitle or "")
    row.set_model(Gtk.StringList.new([l for _, l in items]))
    vals = [v for v, _ in items]
    row.set_selected(vals.index(current) if current in vals else 0)
    row.connect("notify::selected", lambda r, _: on_change(vals[r.get_selected()]))
    group.add(row)
    return row

def spin(group, title, lo, hi, value, on_change, step=1, digits=0, subtitle=None):
    row = Adw.SpinRow.new_with_range(lo, hi, step)
    row.set_title(title)
    if subtitle:
        row.set_subtitle(subtitle)
    row.set_digits(digits)
    row.set_value(value)
    row.connect("notify::value", lambda r, _: on_change(r.get_value()))
    group.add(row)
    return row

def color_row(group, title, value, on_change):
    row = Adw.ActionRow(title=title)
    b = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), valign=Gtk.Align.CENTER)
    b.set_rgba(rgba(value))
    b.connect("notify::rgba", lambda w, _: on_change(rgba_hex(w.get_rgba())))
    row.add_suffix(b)
    row.set_activatable_widget(b)
    group.add(row)
    return row

def choose_file(win, title, mimes, done):
    dlg = Gtk.FileDialog(title=title)
    f = Gtk.FileFilter()
    f.set_name("Supported files")
    for m in mimes:
        f.add_mime_type(m)
    store = Gio.ListStore.new(Gtk.FileFilter)
    store.append(f)
    dlg.set_filters(store)
    def cb(d, res):
        try:
            gf = d.open_finish(res)
        except GLib.Error:
            return
        done(gf.get_path())
    dlg.open(win, None, cb)

def install_css():
    p = Gtk.CssProvider()
    p.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


# ====================================================================== Live wallpaper
class LivePage(Adw.PreferencesPage):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.s = live.load_settings()
        self._groups = []
        self.busy = False

    def _add(self, g):
        self.add(g)
        self._groups.append(g)

    def fill(self):
        for g in self._groups:
            self.remove(g)
        self._groups = []
        s = self.s

        g = Adw.PreferencesGroup(title="Live ASCII wallpapers",
                                 description="Animated wallpapers drawn with characters. Where the desktop is visible they react to the "
                                             "pointer and to clicks; otherwise they drift on their own. They can also react to sound.")
        installed, current = live.plugin_installed(), live.plugin_installed() and live.plugin_current()
        r = Adw.ActionRow(title="Plasma wallpaper plugin",
                          subtitle="Installed and up to date" if current else "Needs an update" if installed else
                          "Not installed yet. It is installed the first time you use a live wallpaper")
        r.add_suffix(button("Update" if installed else "Install", cb=lambda: self._run(live.install_plugin, "Plugin installed. A wallpaper already showing loads the update after Plasma restarts (or log out and back in)")))
        g.add(r)
        r = Adw.ActionRow(title="Back to a picture wallpaper", subtitle="The one that was there before the live wallpaper")
        r.add_suffix(button("Switch back", cb=lambda: self._run(live.back_to_picture, "Picture wallpaper is back")))
        g.add(r)
        self._add(g)

        g = Adw.PreferencesGroup(title="Scenes")
        for sid, name, desc in live.SCENES:
            r = Adw.ActionRow(title=name, subtitle=desc)
            r.add_suffix(button(icon="view-reveal-symbolic", tooltip="Preview in the browser", css=("flat",),
                                cb=lambda sid=sid: live.preview({"scene": sid, "size": self.s["size"]})))
            r.add_suffix(button("Use", cb=lambda sid=sid: self.use("scene", sid)))
            g.add(r)
        self._add(g)

        g = Adw.PreferencesGroup(title="Your pictures and videos",
                                 description="Turn a picture, GIF or video into an ASCII animation that still reacts to the pointer.")
        g.set_header_suffix(button("Convert…", icon="list-add-symbolic", cb=self.ask_convert))
        media = live.media_library()
        if not media:
            g.add(Adw.ActionRow(title="Nothing converted yet", subtitle="Click Convert… and pick a picture, GIF or video"))
        for m in media:
            r = Adw.ActionRow(title=GLib.markup_escape_text(m["name"]),
                              subtitle=f"{m['cols']}×{m['rows']} characters · {m['frames']} frame{'s' if m['frames'] != 1 else ''}"
                                       + (f" · {m['seconds']} s" if m["frames"] > 1 else ""))
            if m.get("thumb"):
                pic = Gtk.Picture.new_for_filename(m["thumb"])
                pic.set_size_request(96, 54)
                pic.set_content_fit(Gtk.ContentFit.COVER)
                pic.add_css_class("media-thumb")
                r.add_prefix(pic)
            r.add_suffix(button(icon="view-reveal-symbolic", tooltip="Preview in the browser", css=("flat",),
                                cb=lambda m=m: live.preview({"anim": m["anim"], "color": self.s["color"]})))
            r.add_suffix(button(icon="user-trash-symbolic", tooltip="Delete", css=("flat",),
                                cb=lambda m=m: (live.delete_media(m), self.fill())))
            r.add_suffix(button("Use", cb=lambda m=m: self.use("anim", m["anim"])))
            g.add(r)
        self._add(g)

        g = Adw.PreferencesGroup(title="Play a video as it is",
                                 description="For ready-made ASCII videos, for example the ASCII Landscapes pack on itch.io. "
                                             "The video loops without sound.")
        vid = s.get("last_video")
        r = Adw.ActionRow(title=GLib.markup_escape_text(Path(vid).name) if vid else "No video chosen",
                          subtitle=GLib.markup_escape_text(str(Path(vid).parent)) if vid else "MP4, WebM, MKV…")
        r.add_suffix(button("Choose…", cb=self.pick_video))
        if vid:
            r.add_suffix(button("Use", cb=lambda: self.use("video", vid)))
        g.add(r)
        self._add(g)

        g = Adw.PreferencesGroup(title="Options", description="Used the next time you pick a wallpaper.")
        def setk(k, cast=lambda v: v):
            def f(v):
                self.s[k] = cast(v)
                live.save_settings(self.s)
            return f
        spin(g, "Character size", 8, 40, s["size"], setk("size", int), subtitle="Smaller means more detail and more work for the GPU")
        spin(g, "Character size of your pictures", 4, 40, s["media_size"], setk("media_size", int), subtitle="For converted pictures and videos")
        spin(g, "Frames per second", 10, 60, s["fps"], setk("fps", int), step=5)
        combo(g, "Change scene", [(0, "Never"), (60, "Every minute"), (300, "Every 5 minutes"), (900, "Every 15 minutes")],
              s["auto"], setk("auto", int))
        combo(g, "Colours of converted pictures", live.COLORS, s["color"], setk("color"))
        sw = Adw.SwitchRow(title="React to sound", subtitle="Listens to the default audio input (the microphone, or a monitor of your speakers)")
        sw.set_active(bool(s["audio"]))
        sw.connect("notify::active", lambda w, _: setk("audio", bool)(w.get_active()))
        g.add(sw)
        scr = [(None, "All screens")] + [(x["i"], core.screen_label(x)) for x in core.screens()]
        self.screen = None
        combo(g, "Screens", scr, None, lambda v: setattr(self, "screen", v))
        self._add(g)

    # ------------------------------------------------------------------ actions
    def _run(self, fn, ok_msg):
        if self.busy:
            return
        self.busy = True
        def done(_, err):
            self.busy = False
            self.win.toast(f"Problem: {err}" if err else ok_msg, timeout=8 if err else 4)
            self.fill()
        bg(lambda: fn(log=lambda m: None), done)

    def use(self, kind, value):
        if self.busy:
            return
        self.busy = True
        cfg = live.config_for(kind, value, self.s)
        self.win.toast("Setting the live wallpaper…", timeout=2)
        def done(_, err):
            self.busy = False
            if err:
                self.win.toast(f"Problem: {err}", timeout=8)
            else:
                self.win.toast("Live wallpaper set", "Undo", self.undo, timeout=10)
            self.fill()
        bg(lambda: live.set_wallpaper(cfg, screen=self.screen, log=lambda m: None), done)

    def undo(self):
        bs = core.list_backups()
        if bs:
            self.win.do_apply(bs[0], ["wallpaper"], restore_point=False, label_done="Wallpaper is back")

    def pick_video(self):
        def done(path):
            self.s["last_video"] = path
            live.save_settings(self.s)
            self.fill()
        choose_file(self.win, "Choose a video", ("video/mp4", "video/webm", "video/x-matroska", "video/quicktime", "image/gif"), done)

    def ask_convert(self):
        choose_file(self.win, "Choose a picture, GIF or video",
                    ("image/png", "image/jpeg", "image/webp", "image/gif", "video/mp4", "video/webm", "video/x-matroska", "video/quicktime"),
                    self._convert_dialog)

    def _convert_dialog(self, path):
        dlg = Adw.AlertDialog(heading="Convert to ASCII", body=Path(path).name)
        grp = Adw.PreferencesGroup()
        name = Adw.EntryRow(title="Name", text=Path(path).stem)
        grp.add(name)
        vals = {"fps": 12, "seconds": 10}
        spin(grp, "Frames per second", 1, 30, 12, lambda v: vals.__setitem__("fps", int(v)), subtitle="Videos and GIFs only")
        spin(grp, "Length in seconds", 1, 60, 10, lambda v: vals.__setitem__("seconds", int(v)), subtitle="A longer one keeps less detail")
        dlg.set_extra_child(grp)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("go", "Convert")
        dlg.set_response_appearance("go", Adw.ResponseAppearance.SUGGESTED)
        def resp(d, r):
            if r != "go":
                return
            self.win.toast("Converting… this can take a moment for long videos", timeout=3)
            def done(info, err):
                self.win.toast(f"Problem: {err}" if err else f"“{info['name']}” is ready", timeout=8 if err else 4)
                self.fill()
            bg(lambda: live.convert(path, name.get_text() or None, None, vals["fps"], vals["seconds"], log=lambda m: None), done)
        dlg.connect("response", resp)
        dlg.present(self.win)


# ====================================================================== Fetch
BASIC = asciiart.ANSI_BASIC
SGR = re.compile(r"\x1b\[([0-9;]*)m")

def ansi_markup(lines):
    """ANSI SGR text -> Pango markup (truecolor, 256 and basic colours, bold)."""
    out = []
    for line in lines:
        fg, bold, pos, parts = None, False, 0, []
        def chunk(text):
            if not text:
                return
            t = GLib.markup_escape_text(text)
            attrs = []
            if fg:
                attrs.append('foreground="#%02x%02x%02x"' % fg)
            if bold:
                attrs.append('weight="bold"')
            parts.append(f"<span {' '.join(attrs)}>{t}</span>" if attrs else t)
        for m in SGR.finditer(line):
            chunk(line[pos:m.start()])
            pos = m.end()
            codes = [int(c) for c in m.group(1).split(";") if c.isdigit()] or [0]
            i = 0
            while i < len(codes):
                c = codes[i]
                if c == 0:
                    fg, bold = None, False
                elif c == 1:
                    bold = True
                elif c == 22:
                    bold = False
                elif 30 <= c <= 37:
                    fg = BASIC[c]
                elif 90 <= c <= 97:
                    fg = asciiart.mix(BASIC[c - 60], (255, 255, 255), 0.25)
                elif c == 39:
                    fg = None
                elif c == 38 and i + 4 < len(codes) and codes[i + 1] == 2:
                    fg = tuple(codes[i + 2:i + 5]); i += 4
                elif c == 38 and i + 2 < len(codes) and codes[i + 1] == 5:
                    fg = asciiart._xterm256(codes[i + 2]); i += 2
                elif c == 48 and i + 4 < len(codes) and codes[i + 1] == 2:
                    i += 4
                i += 1
        chunk(re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", line[pos:]))
        out.append("".join(parts))
    return "\n".join(out)

class FetchCard(Gtk.Button):
    """A thumbnail with a name under it, for a look, theme, logo or font."""
    def __init__(self, name, tooltip, cb):
        super().__init__(tooltip_text=tooltip)
        self.add_css_class("flat")
        self.add_css_class("palette-btn")
        self.picture = {}
        self.area = Gtk.DrawingArea(content_width=128, content_height=84, hexpand=True)
        self.area.set_draw_func(lambda _, cr, w, h: self.picture and render.draw_fetch_card(cr, w, h, **self.picture))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.append(self.area)
        box.append(Gtk.Label(label=name, css_classes=["caption"], ellipsize=Pango.EllipsizeMode.END))
        self.set_child(box)
        self.connect("clicked", lambda *_: cb())

    def draw(self, **picture):
        """picture: what render.draw_fetch_card() needs besides the size."""
        self.picture = picture
        self.area.queue_draw()

    def select(self, on):
        (self.add_css_class if on else self.remove_css_class)("selected")

def card_box(cards):
    fb = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, min_children_per_line=3, max_children_per_line=4,
                     column_spacing=6, row_spacing=6, homogeneous=True)
    for c in cards:
        fb.append(c)
    return fb

class Gallery(Adw.PreferencesGroup):
    """Ready-made themes, logos and fonts. settings() returns what they are compared with, or None when nothing is
    selected. pick(change) has to call change(settings) and show the result."""
    KINDS = {"themes": ("Themes", looks.use_theme, looks.current_theme), "logos": ("Logos", looks.use_logo, looks.current_logo),
             "fonts": ("Fonts", looks.use_font, looks.current_font)}
    pictures = {}   # logos that are the same for everyone, shared by the Fetch tab and the preset editor

    def __init__(self, settings, pick, about):
        super().__init__(title="Ready-made", description=about)
        self.settings, self.word, self.cards = settings, None, {}
        names = {"themes": {k: L["name"] for k, L in looks.LOOKS.items()}, "logos": {k: looks.logo_name(k) for k in looks.LOGOS},
                 "fonts": {k: name for k, (name, _) in looks.FONTS.items()}}
        tabs, stack = Adw.ToggleGroup(homogeneous=True, margin_bottom=10), Gtk.Stack(vhomogeneous=False)
        for kind, (title, use, _) in self.KINDS.items():
            tabs.add(Adw.Toggle(label=title, name=kind))
            self.cards[kind] = {k: FetchCard(name, None, lambda use=use, k=k: pick(lambda s: use(s, k))) for k, name in names[kind].items()}
            stack.add_named(card_box(self.cards[kind].values()), kind)
        tabs.set_active_name("themes")
        tabs.connect("notify::active-name", lambda t, _: stack.set_visible_child_name(t.get_active_name()))
        self.add(tabs)
        self.add(stack)

    def refresh(self):
        """Mark what the settings contain, and draw the words again when your own word or its colours changed."""
        s = self.settings()
        for kind, (_, _, current) in self.KINDS.items():
            now = current(s) if s else None
            for k, card in self.cards[kind].items():
                card.select(k == now)
        s = copy.deepcopy(s or fetch.load_settings())
        word = json.dumps([s["logo"].get(k) for k in ("text", "colors", "gradient")])
        if word == self.word:
            return
        self.word = word
        def show(card, picture):
            if self.word == word:
                card.draw(**picture)
            return False
        def work():
            for kind, (_, use, _) in self.KINDS.items():
                for k, card in self.cards[kind].items():
                    t = copy.deepcopy(s)
                    use(t, k)
                    L = t["logo"]
                    key = L["image"] if L["source"] == "image" else None
                    try:
                        grid = self.pictures.get(key) or fetch.logo_grid(L)
                    except Exception:   # the card then has only its name
                        grid = None
                    if key:
                        self.pictures[key] = grid
                    GLib.idle_add(show, card, {"grid": grid, "back": "#15171b", "labels": t["info"]["palette"] if kind == "themes" else ()})
        bg(work)


class FetchSettings:
    """The rows for the logo, its animation and the info lines on a preferences page, for the Fetch tab and the preset
    editor. They write into the settings given to build() and call changed() after each edit."""
    def __init__(self, page, win, changed, on_start=None):
        self.page, self.win, self.changed, self.on_start = page, win, changed, on_start
        self.s, self._groups = None, []

    def clear(self):
        for g in self._groups:
            self.page.remove(g)
        self._groups = []

    def _add(self, g):
        self._groups.append(g)
        self.page.add(g)

    def build(self, s):
        self.clear()
        self.s = s
        L, I = self.s["logo"], self.s["info"]
        def setL(k, cast=lambda v: v, rebuild=False):
            def f(v):
                L[k] = cast(v)
                if rebuild:
                    self._visibility()
                self.changed()
            return f

        g = Adw.PreferencesGroup(title="Logo")
        self.r_source = combo(g, "Logo", fetch.SOURCES, L["source"], setL("source", rebuild=True))
        self.r_shape = combo(g, "Shape", fetch.SHAPE_NAMES, L["shape"], setL("shape"))
        self.r_text = Adw.EntryRow(title="Text (\\n for a new line)", text=L["text"])
        self.r_text.connect("changed", lambda e: setL("text")(e.get_text()))
        g.add(self.r_text)
        self.r_font = Adw.EntryRow(title="Font (a name like “Fira Code:bold” or a file)", text=looks.short_font(L["font"]))
        self.r_font.connect("changed", lambda e: setL("font", looks.full_font)(e.get_text()))
        g.add(self.r_font)
        self.r_image = Adw.ActionRow(title="Picture", subtitle=self._image_name())
        self.r_image.add_suffix(button("Choose…", cb=lambda: choose_file(self.win, "Choose a picture", ("image/png", "image/jpeg", "image/webp", "image/gif"), self._set_image)))
        g.add(self.r_image)
        self.r_style = combo(g, "Drawn with", asciiart.STYLES, L["style"], setL("style"))
        self.r_rows = spin(g, "Height in lines", 3, 30, L["rows"], setL("rows", int))
        self.r_grad = combo(g, "Colours", fetch.GRADIENTS, L["gradient"], setL("gradient", rebuild=True))
        cols = (L["colors"] + ["#bb9af7"])[:2]
        L["colors"] = cols
        self.r_c1 = color_row(g, "First colour", cols[0], lambda v: (L["colors"].__setitem__(0, v), self.changed()))
        self.r_c2 = color_row(g, "Second colour", cols[1], lambda v: (L["colors"].__setitem__(1, v), self.changed()))
        self._add(g)

        g = Adw.PreferencesGroup(title="Animation", description="Plays when rice-fetch runs, then the logo stays put.")
        self.r_effect = combo(g, "Effect", fetch.EFFECTS, L["effect"], setL("effect"))
        spin(g, "Length in seconds", 0.4, 8, L["seconds"], setL("seconds", float), step=0.2, digits=1)
        pad = (L.get("padding") or [1, 2, 3]) + [0, 0, 0]
        L["padding"] = pad[:3]
        spin(g, "Space above the logo", 0, 10, pad[0], lambda v: (L["padding"].__setitem__(0, int(v)), self.changed()))
        spin(g, "Space left of the logo", 0, 20, pad[1], lambda v: (L["padding"].__setitem__(1, int(v)), self.changed()))
        spin(g, "Space between logo and info", 0, 20, pad[2], lambda v: (L["padding"].__setitem__(2, int(v)), self.changed()))
        self._add(g)

        if self.on_start:
            g = Adw.PreferencesGroup(title="When a terminal opens", description="Saved right away, for kitty (zsh) and fish")
            combo(g, "Show", fetch.START, s.get("start", "anim"), self.on_start)
            self._add(g)

        g = Adw.PreferencesGroup(title="Info lines")
        def setI(k):
            def f(v):
                I[k] = v
                self._visibility()
                self.changed()
            return f
        combo(g, "Layout", fetch.LAYOUTS, I["style"], setI("style"))
        self.r_title = Adw.EntryRow(title="Title", text=I.get("title", ""))
        self.r_title.connect("changed", lambda e: setI("title")(e.get_text()))
        g.add(self.r_title)
        combo(g, "Icon colours", {"cycle": "A different colour per line", "accent": "One accent colour"}, I["color_mode"], setI("color_mode"))
        color_row(g, "Accent", I["accent"], setI("accent"))
        color_row(g, "Labels and frame", I["frame"], setI("frame"))
        self._add(g)
        self.mod_group = None
        self._build_modules()
        self._visibility()

    def _build_modules(self):
        if self.mod_group:
            self.page.remove(self.mod_group)
            self._groups.remove(self.mod_group)
        g = Adw.PreferencesGroup(title="Lines", description="Switch lines on or off, edit the Nerd Font icon and the label, and change the order.")
        mods = self.s["modules"]
        for i, m in enumerate(mods):
            r = Adw.ActionRow(title=fetch.MOD[m["id"]][3]["type"])
            icon = Gtk.Entry(text=m["icon"], width_chars=2, max_width_chars=3, valign=Gtk.Align.CENTER, xalign=0.5)
            icon.connect("changed", lambda e, m=m: (m.__setitem__("icon", e.get_text()), self.changed()))
            r.add_prefix(icon)
            lab = Gtk.Entry(text=m["label"], width_chars=10, valign=Gtk.Align.CENTER)
            lab.connect("changed", lambda e, m=m: (m.__setitem__("label", e.get_text() or m["id"]), self.changed()))
            r.add_suffix(lab)
            up = button(icon="go-up-symbolic", tooltip="Move up", css=("flat",), cb=lambda i=i: self._move(i, -1))
            up.set_sensitive(i > 0)
            dn = button(icon="go-down-symbolic", tooltip="Move down", css=("flat",), cb=lambda i=i: self._move(i, 1))
            dn.set_sensitive(i < len(mods) - 1)
            r.add_suffix(up)
            r.add_suffix(dn)
            sw = Gtk.Switch(active=m["on"], valign=Gtk.Align.CENTER)
            sw.connect("notify::active", lambda w, _, m=m: (m.__setitem__("on", w.get_active()), self.changed()))
            r.add_suffix(sw)
            g.add(r)
        self.mod_group = g
        self._add(g)

    def _move(self, i, d):
        mods = self.s["modules"]
        j = i + d
        if 0 <= j < len(mods):
            mods[i], mods[j] = mods[j], mods[i]
            self._build_modules()
            self.changed()

    def _visibility(self):
        L, src = self.s["logo"], self.s["logo"]["source"]
        self.r_shape.set_visible(src == "shape")
        self.r_text.set_visible(src == "text")
        self.r_font.set_visible(src == "text")
        self.r_image.set_visible(src == "image")
        for r in (self.r_style, self.r_rows):
            r.set_visible(src in ("shape", "text", "image"))
        self.r_grad.set_visible(src != "none")
        own = L["gradient"] == "original"
        self.r_c1.set_visible(src != "none" and not own)
        self.r_c2.set_visible(src != "none" and not own)
        self.r_title.set_visible(self.s["info"]["style"] in ("tree", "panel"))

    def _image_name(self):
        path = self.s["logo"]["image"]
        if path and Path(path).parent == fetch.OWN / "logos":
            return "Ready-made: " + GLib.markup_escape_text(Path(path).stem.replace("-", " "))
        return GLib.markup_escape_text(path or "PNG, JPG, WebP or an animated GIF")

    def _set_image(self, path):
        self.s["logo"]["image"] = path
        self.r_image.set_subtitle(self._image_name())
        if path.lower().endswith(".gif") and asciiart.image_frame_count(path) > 1:
            self.s["logo"]["effect"] = "gif"
            self.r_effect.set_selected(list(fetch.EFFECTS).index("gif"))
        self.changed()


class FetchPage(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.win = win
        self.s, self.stamp = None, 0     # the settings on screen, and which saved ones they came from
        self.anim, self.info, self.frame_i, self.timer, self.pending = None, [], 0, None, None
        self.built = False

    def fill(self):
        if self.built:
            if fetch.stamp() != self.stamp:   # a preset, a restore point or the command line changed the fetch
                self.load()
            else:
                self.schedule()
            return
        self.built = True
        # left: live preview
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18, margin_bottom=18, margin_start=18, margin_end=6)
        left.set_size_request(560, -1)
        sc = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        self.preview = Gtk.Label(xalign=0, yalign=0, selectable=True)
        self.preview.add_css_class("fetch-preview")
        self.preview.set_valign(Gtk.Align.START)
        sc.set_child(self.preview)
        left.append(sc)
        row = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        row.append(button("Replay", icon="media-playlist-repeat-symbolic", cb=self.replay))
        row.append(button("Open in a terminal", icon="utilities-terminal-symbolic", cb=self.play_in_terminal))
        self.restore_btn = button("Put my old config back", cb=self.restore)
        row.append(self.restore_btn)
        row.append(button("Apply", cb=self.apply, css=("suggested-action",)))
        left.append(row)
        self.status = Gtk.Label(xalign=1, css_classes=["dim-label"], wrap=True)
        left.append(self.status)
        self.append(left)
        # right: settings
        self.page = Adw.PreferencesPage(hexpand=True)
        self.page.set_size_request(460, -1)
        self.append(self.page)
        self.gallery = Gallery(lambda: self.s, self.pick, "A theme sets the logo, its animation and the info lines. To get its wallpaper and "
                               "kitty colours too, customize a preset and choose it under Look.")
        self.page.add(self.gallery)
        self.settings = FetchSettings(self.page, self.win, self.schedule, self.set_start)
        self.load()

    # ------------------------------------------------------------------ settings
    def load(self):
        self.s, self.stamp = fetch.load_settings(), fetch.stamp()
        self.settings.build(self.s)
        self.schedule()

    def pick(self, change):
        change(self.s)
        self.settings.build(self.s)
        self.schedule()

    def set_start(self, v):
        self.s["start"] = v
        seen = fetch.stamp() == self.stamp
        def done(_, err):
            if seen:
                self.stamp = fetch.stamp()
            self.win.toast(f"Problem: {err}" if err else f"New terminals show: {fetch.START[v].lower()}")
        bg(lambda: fetch.set_start(v, log=lambda m: None), done)

    # ------------------------------------------------------------------ preview
    def schedule(self):
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(300, self._render)

    def _render(self):
        self.pending = None
        self.gallery.refresh()
        s = copy.deepcopy(self.s)
        def work():
            ap = fetch.write_files(s, fetch.preview_dir())
            A = json.loads(ap.read_text())
            return A, fetch.info_lines(A["config"])
        def done(res, err):
            if err:
                self.status.set_label(f"Problem: {err}")
                return
            self.anim, self.info = res
            self.status.set_label("In use: open a terminal or run rice-fetch" if fetch.is_applied() else
                                  "Not applied yet. Apply writes ~/.config/fastfetch/config.jsonc (your old one is kept)")
            self.restore_btn.set_visible(fetch.ORIGINAL.exists() or fetch.is_applied())
            self.replay()
        bg(work, done)
        return False

    def replay(self):
        if not self.anim:
            return
        if self.timer:
            GLib.source_remove(self.timer)
        self.frame_i = 0
        A = self.anim
        n = len(A["frames"])
        total = n if not A.get("loop") else max(n, int(A.get("seconds", 1.6) * A.get("fps", 24)))
        def tick():
            fr = A["frames"][self.frame_i % n] if self.frame_i < total else A["frames"][-1]
            self.preview.set_markup(ansi_markup(fetch.compose(A, fr, self.info)))
            self.frame_i += 1
            if self.frame_i > total:
                self.timer = None
                return False
            return True
        tick()
        self.timer = GLib.timeout_add(int(1000 / A.get("fps", 24)), tick)

    # ------------------------------------------------------------------ buttons
    def apply(self):
        s = copy.deepcopy(self.s)
        def done(_, err):
            if not err:
                self.stamp = fetch.stamp()
            self.win.toast(f"Problem: {err}" if err else "fastfetch is set up. New terminals show it, or run rice-fetch", timeout=6)
            self.schedule()
        bg(lambda: fetch.apply(s, log=lambda m: None), done)

    def restore(self):
        fetch.restore_original(log=lambda m: None)
        self.win.toast("Your previous fastfetch config is back")
        self.schedule()

    def play_in_terminal(self):
        ap = fetch.write_files(copy.deepcopy(self.s), fetch.preview_dir())
        from .cli_ascii import rice_fetch_path
        cmd = f"clear; '{sys.executable}' '{rice_fetch_path()}' --anim '{ap}' --loop; echo; read -n 1 -s -p 'Press a key to close'"
        for term in (["kitty", "bash", "-c", cmd], ["konsole", "-e", "bash", "-c", cmd]):
            if shutil.which(term[0]):
                subprocess.Popen(term, start_new_session=True)
                return
        self.win.toast("No terminal found (kitty or konsole)")
