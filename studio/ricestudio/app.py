"""Rice Studio – GTK4/libadwaita front end."""
import copy, os, shlex, shutil, subprocess, sys, threading
from datetime import datetime
from pathlib import Path

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from . import app_ascii, core, details, fetch, lightdark, looks, palettes, render, skin, update, watch, webapp

APP_ID = "dev.rice.Studio"

CSS = """
.preset-card { border-radius: 16px; padding: 0; }
.preset-card picture { border-radius: 16px 16px 0 0; }
.preset-card .card-body { padding: 12px 14px 14px 14px; }
.preset-title { font-weight: 700; font-size: 1.08em; }
.badge { background: alpha(@accent_bg_color, 0.9); color: @accent_fg_color; border-radius: 99px;
         padding: 2px 10px; font-size: 0.8em; font-weight: 700; margin: 10px; }
.chip { background: alpha(currentColor, 0.08); border-radius: 99px; padding: 1px 9px; font-size: 0.82em; }
.wall-btn { padding: 4px; border-radius: 12px; }
.wall-btn picture { border-radius: 9px; }
.wall-btn.selected { box-shadow: inset 0 0 0 3px @accent_color; background: alpha(@accent_color, 0.15); }
.palette-btn { padding: 6px; border-radius: 12px; }
.palette-btn.selected { box-shadow: inset 0 0 0 3px @accent_color; }
.preview-frame { border-radius: 14px; background: #15171b; }
.section-hint { opacity: 0.7; }
.log-view { font-family: monospace; font-size: 0.9em; }
"""

def rgba(hexstr):
    c = Gdk.RGBA()
    c.parse(hexstr or "#000000")
    return c

def rgba_hex(c):
    return "#{:02x}{:02x}{:02x}".format(int(c.red * 255), int(c.green * 255), int(c.blue * 255))

def bg(fn, done=None):
    """Run fn in a thread, call done(result, error) on the main loop."""
    def work():
        try:
            res, err = fn(), None
        except Exception as e:
            res, err = None, e
        if done:
            GLib.idle_add(lambda: (done(res, err), False)[1])
    threading.Thread(target=work, daemon=True).start()

def icon_button(icon, tooltip, cb=None, css=("flat",)):
    b = Gtk.Button(icon_name=icon, tooltip_text=tooltip)
    for c in css:
        b.add_css_class(c)
    if cb:
        b.connect("clicked", lambda *_: cb())
    return b

def label(text, css=(), xalign=0, wrap=False, **kw):
    l = Gtk.Label(label=text, xalign=xalign, wrap=wrap, **kw)
    for c in css:
        l.add_css_class(c)
    return l


# ====================================================================== drawing widgets
class DesktopPreview(Gtk.DrawingArea):
    def __init__(self, get_preset):
        super().__init__(hexpand=True)
        self.get_preset = get_preset
        self.layout_cache, self.fetch = None, None
        self.set_content_height(250)
        self.set_draw_func(self._draw)

    def invalidate_layout(self):
        self.layout_cache = None
        self.queue_draw()

    def _draw(self, area, cr, w, h):
        p = self.get_preset()
        if not p:
            return
        if self.layout_cache is None:
            self.layout_cache = p.layout_summary(core.screens()) or False
        render.draw_desktop(cr, w, h, p, core.screens(), self.layout_cache or None, fetch=self.fetch)

class TerminalPreview(Gtk.DrawingArea):
    def __init__(self, get_preset):
        super().__init__(hexpand=True, vexpand=True)
        self.get_preset = get_preset
        self.fetch = None       # what fetch.preview() returned, or None for a sample command
        self.set_content_height(250)
        self.set_draw_func(self._draw)

    def _draw(self, area, cr, w, h):
        p = self.get_preset()
        if p:
            m = 14
            render.draw_terminal(cr, m, m, w - 2 * m, h - 2 * m, p, scale=max(0.6, min(1.15, (h - 2 * m) / 230)), fetch=self.fetch)

class Swatch(Gtk.DrawingArea):
    def __init__(self, pal):
        super().__init__()
        self.pal = pal
        self.set_size_request(118, 52)
        self.set_draw_func(self._draw)

    def _draw(self, a, cr, w, h):
        p = self.pal
        render.rrect(cr, 0, 0, w, h, 9)
        cr.set_source_rgba(*render.hex2rgb(p["background"]))
        cr.fill()
        for i, k in enumerate(["color1", "color2", "color3", "color4", "color5", "color6"]):
            cr.set_source_rgba(*render.hex2rgb(p[k]))
            render.rrect(cr, 8 + i * ((w - 16) / 6), h - 18, (w - 16) / 6 - 3, 10, 3)
            cr.fill()
        render.text(cr, p["name"], 8, 6, 12, p["foreground"], bold=True, maxw=w - 14)


# ====================================================================== preset card
class PresetCard(Gtk.Box):
    def __init__(self, win, preset):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, width_request=330)
        self.add_css_class("card")
        self.add_css_class("preset-card")
        self.win, self.preset = win, preset
        ov = Gtk.Overlay()
        if preset.preview:
            pic = Gtk.Picture.new_for_filename(str(preset.preview))
        else:
            pic = Gtk.Picture()
        pic.set_content_fit(Gtk.ContentFit.COVER)
        pic.set_size_request(330, 140)
        pic.set_can_shrink(True)
        ov.set_child(pic)
        if preset.id == core.current_preset_id():
            b = label("In use", ("badge",), halign=Gtk.Align.START, valign=Gtk.Align.START)
            ov.add_overlay(b)
        self.append(ov)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        body.add_css_class("card-body")
        body.append(label(preset.name, ("preset-title",), ellipsize=3))
        if preset.data.get("description"):
            body.append(label(preset.data["description"], ("dim-label",), ellipsize=3))
        chips = Gtk.Box(spacing=6)
        d = preset.data
        tags = []
        if d.get("layout", {}).get("captured"):
            tags.append("Panels and widgets")
        tags.append("Own kitty config" if d["terminal"].get("mode") == "raw" else d["terminal"]["colors"].get("name", "Custom"))
        tags.append(core.color_schemes().get(d["desktop"].get("colorscheme") or "", {}).get("name", d["desktop"].get("colorscheme") or ""))
        for t in tags[:3]:
            chips.append(label(t, ("chip",), ellipsize=3))
        body.append(chips)

        row = Gtk.Box(spacing=6, margin_top=6)
        apply_b = Gtk.Button()
        apply_b.set_child(Adw.ButtonContent(icon_name="object-select-symbolic", label="Apply"))
        apply_b.add_css_class("suggested-action")
        apply_b.add_css_class("pill")
        apply_b.connect("clicked", lambda *_: win.ask_apply(preset))
        row.append(apply_b)
        edit_b = Gtk.Button()
        edit_b.set_child(Adw.ButtonContent(icon_name="document-edit-symbolic", label="Customize"))
        edit_b.add_css_class("pill")
        edit_b.connect("clicked", lambda *_: win.open_editor(preset))
        row.append(edit_b)
        spacer = Gtk.Box(hexpand=True)
        row.append(spacer)
        menu = Gio.Menu()
        menu.append("Duplicate", f"win.duplicate::{preset.id}")
        menu.append("Rename", f"win.rename::{preset.id}")
        menu.append("Open folder", f"win.open-folder::{preset.id}")
        menu.append("Delete", f"win.delete::{preset.id}")
        mb = Gtk.MenuButton(icon_name="view-more-symbolic", menu_model=menu, tooltip_text="More")
        mb.add_css_class("flat")
        row.append(mb)
        body.append(row)
        self.append(body)


# ====================================================================== editor
class Editor(Adw.NavigationPage):
    def __init__(self, win, preset):
        super().__init__(title=preset.name, tag="editor")
        self.win = win
        self.orig = preset
        self.work = core.Preset.__new__(core.Preset)
        self.work.path, self.work.data = preset.path, copy.deepcopy(preset.data)
        self.dirty = self.new_system = False
        self.fetch_view, self.fetch_wait, self.fetch_job, self.fetch_off = None, None, None, None
        self.set_can_pop(False)

        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_back_button=False)
        back = icon_button("go-previous-symbolic", "Back to presets", self.on_back)
        hb.pack_start(back)
        self.title = Adw.WindowTitle(title=preset.name, subtitle="Customize")
        hb.set_title_widget(self.title)
        self.save_apply = Gtk.Button(label="Save and apply")
        self.save_apply.connect("clicked", lambda *_: self.save(apply=True))
        self.save_b = Gtk.Button(label="Save")
        self.save_b.add_css_class("suggested-action")
        self.save_b.connect("clicked", lambda *_: self.save())
        hb.pack_end(self.save_apply)
        hb.pack_end(self.save_b)
        tv.add_top_bar(hb)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, wide_handle=True, position=700,
                          shrink_start_child=False, shrink_end_child=False)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_start=14, margin_end=8, margin_top=10, margin_bottom=14)
        left.append(label("Desktop preview", ("heading",)))
        f1 = Gtk.Frame()
        f1.add_css_class("preview-frame")
        self.dprev = DesktopPreview(lambda: self.work)
        f1.set_child(self.dprev)
        left.append(f1)
        left.append(label("Terminal and prompt", ("heading",)))
        f2 = Gtk.Frame()
        f2.add_css_class("preview-frame")
        self.tprev = TerminalPreview(lambda: self.work)
        f2.set_child(self.tprev)
        left.append(f2)
        left.append(label("Previews are drawn from your real screen arrangement. Clock, apps and window contents are placeholders.",
                          ("caption", "dim-label"), wrap=True))
        paned.set_start_child(left)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, width_request=480)
        self.stack = Adw.ViewStack(vexpand=True)
        sw = Adw.InlineViewSwitcher(stack=self.stack, margin_top=10, margin_start=12, margin_end=12, margin_bottom=4)
        sw.set_display_mode(Adw.InlineViewSwitcherDisplayMode.BOTH)
        right.append(sw)
        right.append(self.stack)
        paned.set_end_child(right)
        tv.set_content(paned)
        self.set_child(tv)

        self.corners_changed = lambda: None     # the Terminal tab puts its refresh here
        self._build_wallpaper()
        self._build_look()
        self._build_terminal()
        self._build_shell()
        self._build_fetch()
        self._build_layout()
        self.stack.connect("notify::visible-child-name", lambda *_: self._on_tab())
        self._read_fetch()

    # ------------------------------------------------------------------ helpers
    def changed(self, layout=False):
        self.dirty = True
        self.title.set_subtitle("Unsaved changes")
        if layout:
            self.dprev.invalidate_layout()
        self.dprev.queue_draw()
        self.tprev.queue_draw()
        self._mark_look()
        if self.fetch_wait:
            GLib.source_remove(self.fetch_wait)
        self.fetch_wait = GLib.timeout_add(300, self._read_fetch)

    def _on_tab(self):
        if self.stack.get_visible_child_name() == "look":
            self._draw_looks()
        self._show_fetch()

    def _read_fetch(self):
        """Get the preset's own fetch ready for the previews, in a thread because fastfetch has to run for it."""
        self.fetch_wait = None
        self.gallery.refresh()
        p = core.Preset.__new__(core.Preset)
        p.path, p.data = self.work.path, copy.deepcopy(self.work.data)
        job = self.fetch_job = object()
        def done(view, err):
            if job is self.fetch_job:   # otherwise a newer one is on its way
                self.fetch_view = view
                self.fetch_group.set_description(GLib.markup_escape_text(f"Problem: {err}") if err else self.FETCH_ABOUT)
                self._show_fetch()
        bg(lambda: fetch.preview_of(p), done)
        return False

    def _show_fetch(self):
        """The terminal preview keeps its sample command where you choose its colours and prompt."""
        self.dprev.fetch = self.fetch_view
        self.tprev.fetch = self.fetch_view if self.stack.get_visible_child_name() in ("look", "fetch") else None
        self.dprev.queue_draw()
        self.tprev.queue_draw()

    def _page(self, name, title, icon):
        page = Adw.PreferencesPage()
        self.stack.add_titled_with_icon(page, name, title, icon)
        return page

    def _combo(self, group, title, items, current, on_change, subtitle=None):
        """items: list of (value, label)."""
        row = Adw.ComboRow(title=title)
        if subtitle:
            row.set_subtitle(subtitle)
        row.set_model(Gtk.StringList.new([l for _, l in items]))
        vals = [v for v, _ in items]
        row.set_selected(vals.index(current) if current in vals else 0)
        row.connect("notify::selected", lambda r, _: on_change(vals[r.get_selected()]))
        row.set_enable_search(len(items) > 12)
        group.add(row)
        return row

    def _color_row(self, group, title, getter, setter):
        row = Adw.ActionRow(title=title)
        btn = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), valign=Gtk.Align.CENTER)
        btn.set_rgba(rgba(getter()))
        def on(b, _):
            setter(rgba_hex(b.get_rgba()))
            self.changed()
        btn.connect("notify::rgba", on)
        row.add_suffix(btn)
        row.set_activatable_widget(btn)
        group.add(row)
        btn._row = row
        return btn

    # ------------------------------------------------------------------ wallpaper page
    def _build_wallpaper(self):
        page = self._page("wallpaper", "Wallpaper", "image-x-generic-symbolic")
        d = self.work.data["desktop"]
        g = Adw.PreferencesGroup(title="Where should the picture go?",
                                 description="Choose a target, then click a wallpaper. Ultrawide screens automatically get the 21:9 version.")
        self.target = Adw.ToggleGroup(margin_top=6)
        self.target.add(Adw.Toggle(label="All screens", name="all"))
        for s in core.screens():
            self.target.add(Adw.Toggle(label=f"Screen {s['i'] + 1}", name=str(s["i"]), tooltip=core.screen_label(s)))
        self.target.add(Adw.Toggle(label="Lock screen", name="lock"))
        self.target.set_active_name("all")
        self.target.connect("notify::active-name", lambda *_: self._refresh_wall_selection())
        g.add(self.target)
        self.wall_status = Adw.ActionRow(title="Current choice")
        self.reset_screen = Gtk.Button(label="Same as all screens", valign=Gtk.Align.CENTER)
        self.reset_screen.add_css_class("flat")
        self.reset_screen.connect("clicked", lambda *_: self._set_wall(None))
        self.wall_status.add_suffix(self.reset_screen)
        g.add(self.wall_status)
        add = Gtk.Button(valign=Gtk.Align.CENTER)
        add.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label="Use my own picture…"))
        add.connect("clicked", lambda *_: self._pick_file())
        add.add_css_class("flat")
        g.set_header_suffix(add)
        page.add(g)

        self.wall_buttons = {}
        groups = {}
        for it in core.wallpaper_library():
            groups.setdefault(it["group"], []).append(it)
        for gname, items in groups.items():
            pg = Adw.PreferencesGroup(title=gname)
            fb = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=6, min_children_per_line=3,
                             column_spacing=6, row_spacing=6, homogeneous=True)
            for it in items:
                b = Gtk.Button(tooltip_text=it["name"])
                b.add_css_class("flat")
                b.add_css_class("wall-btn")
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                pic = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, can_shrink=True)
                pic.set_size_request(132, 74)
                box.append(pic)
                box.append(label(it["name"], ("caption",), xalign=0.5, ellipsize=3))
                b.set_child(box)
                b.connect("clicked", lambda _b, i=it["id"]: self._set_wall(i))
                fb.append(Adw.Clamp(maximum_size=170, tightening_threshold=170, child=b))
                self.wall_buttons[it["id"]] = b
                self._load_thumb(pic, it["std"])
                pic.set_size_request(150, 84)
            pg.add(fb)
            page.add(pg)
        self._refresh_wall_selection()

    def _load_thumb(self, pic, path):
        bg(lambda: core.thumbnail(path, 360), lambda t, e: t and pic.set_filename(t))

    def _current_wall_choice(self):
        d = self.work.data["desktop"]
        t = self.target.get_active_name()
        if t == "all":
            return d["wallpaper"].get("all"), False
        if t == "lock":
            return d.get("lockscreen"), False
        own = d["wallpaper"].get("screens", {}).get(t)
        return own or d["wallpaper"].get("all"), not own

    def _refresh_wall_selection(self):
        choice, inherited = self._current_wall_choice()
        for cid, b in self.wall_buttons.items():
            (b.add_css_class if cid == choice else b.remove_css_class)("selected")
        t = self.target.get_active_name()
        self.wall_status.set_subtitle(GLib.markup_escape_text(core.wallpaper_name(choice, self.work.path)) + ("  (same as all screens)" if inherited and t not in ("all", "lock") else ""))
        self.reset_screen.set_visible(t not in ("all", "lock") and not inherited)

    def _set_wall(self, choice):
        d = self.work.data["desktop"]
        t = self.target.get_active_name()
        if t == "all":
            d["wallpaper"]["all"] = choice
            d["wallpaper"]["screens"] = {}  # one click on "all" really means all
        elif t == "lock":
            d["lockscreen"] = choice
        else:
            scr = d["wallpaper"].setdefault("screens", {})
            if choice is None:
                scr.pop(t, None)
            else:
                scr[t] = choice
        self._refresh_wall_selection()
        self.changed()

    def _pick_file(self):
        dlg = Gtk.FileDialog(title="Choose a wallpaper")
        f = Gtk.FileFilter()
        f.set_name("Images")
        for m in ("image/png", "image/jpeg", "image/webp"):
            f.add_mime_type(m)
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        dlg.set_filters(store)
        def done(d, res):
            try:
                gf = d.open_finish(res)
            except GLib.Error:
                return
            self._set_wall("file:" + gf.get_path())
        dlg.open(self.win, None, done)

    # ------------------------------------------------------------------ look page
    def _build_look(self):
        self.look_page = self._page("look", "Look", "applications-graphics-symbolic")
        g = Adw.PreferencesGroup(title="Ready-made looks", description="A click sets the wallpaper, terminal, prompt and fetch. "
                                                                       "Colours, icons and panels stay as they are.")
        self.look_cards = {k: app_ascii.FetchCard(L["name"], L["about"], lambda k=k: self._use_look(k)) for k, L in looks.LOOKS.items()}
        g.add(app_ascii.card_box(self.look_cards.values()))
        self.look_page.add(g)
        g = self.mode_group = Adw.PreferencesGroup(title="Light or dark")
        self.mode = Adw.ToggleGroup(homogeneous=True)
        self.mode.add(Adw.Toggle(label="Light", icon_name="weather-clear-symbolic", name="light"))
        self.mode.add(Adw.Toggle(label="Dark", icon_name="weather-clear-night-symbolic", name="dark"))
        self.mode.connect("notify::active-name", lambda *_: self._set_mode(self.mode.get_active_name()))
        g.add(self.mode)
        self.look_page.add(g)
        self._draw_looks()
        self._mark_look()
        self._fill_look()

    def _draw_looks(self):
        s = looks.fetch_of(self.work.data)
        def picture(k):
            t, pal, L = copy.deepcopy(s), palettes.palette_copy(k), looks.LOOKS[k]
            looks.use_theme(t, k)
            wall = core.resolve_wallpaper(looks.wallpaper(k), core.screens()[0])
            return {"grid": fetch.logo_grid(t["logo"]), "back": pal["background"], "fg": pal["foreground"], "labels": L["labels"].split(),
                    "wall": core.thumbnail(wall, 480) if wall else None, "opacity": L["terminal"]["opacity"]}
        for k, card in self.look_cards.items():
            bg(lambda k=k: picture(k), lambda pic, err, card=card: pic and card.draw(**pic))

    def _mark_look(self):
        now = looks.current_look(self.work.data)
        for k, card in self.look_cards.items():
            card.select(k == now)

    def _mark_mode(self):
        mode = lightdark.mode(self.work.data["desktop"])
        self.mode.set_active_name(mode)
        # both texts wrap into the same number of lines, so the switch doesn't move under the mouse
        self.mode_group.set_description(("Switches the colour scheme, panels, icons and window borders together. " if mode else
                                         "This preset isn't clearly light or dark. One click makes all parts match. ") +
                                        "Wallpaper, terminal, accent and cursor stay as they are.")

    def _set_mode(self, to):
        d = self.work.data["desktop"]
        if to in (None, lightdark.mode(d)):   # set by _mark_mode, not by a click
            return
        if lightdark.switch(d, to):
            self.changed(layout=True)
            self._fill_look()
            self._fill_layout()
        else:
            self.win.toast(f"No {to} colour scheme is installed")
            self._mark_mode()

    def _use_look(self, key):
        d = self.work.data
        own = [name for part, name in (("terminal", "kitty"), ("shell", "zsh"), ("fetch", "fastfetch")) if (d.get(part) or {}).get("mode") == "raw"]
        if own:
            self.win.toast(f"If you save, this preset uses the look instead of your own {'/'.join(own)} files", timeout=8)
        looks.use_look(d, key)
        self._refresh_wall_selection()
        self._fill_terminal()
        self._fill_shell()
        self._fill_fetch()
        self.changed()

    def _fill_look(self):
        page = self.look_page
        self._clear(page)
        d = self.work.data["desktop"]
        self._add(page, self._global_theme_group(d))
        g = Adw.PreferencesGroup(title="Colours", description="The colour scheme paints windows and panels; the accent is used for highlights.")
        schemes = core.color_schemes()
        items = sorted(((k, v["name"]) for k, v in schemes.items()), key=lambda x: x[1].lower())
        def setter(key):
            def f(v):
                d[key] = v
                self._mark_mode()
                self.changed()
            return f
        self._combo(g, "Colour scheme", items, d.get("colorscheme"), setter("colorscheme"))
        acc_sw = Adw.SwitchRow(title="Custom accent colour", subtitle="Off = use the colour scheme's own accent",
                               active=bool(d.get("accent")))
        g.add(acc_sw)
        self.acc_btn = self._color_row(g, "Accent", lambda: d.get("accent") or core.scheme_colors(d.get("colorscheme"))["accent"],
                                       lambda v: d.__setitem__("accent", v))
        self.acc_btn._row.set_sensitive(bool(d.get("accent")))
        def on_acc(sw, _):
            self.acc_btn._row.set_sensitive(sw.get_active())
            d["accent"] = rgba_hex(self.acc_btn.get_rgba()) if sw.get_active() else None
            self.changed()
        acc_sw.connect("notify::active", on_acc)
        self._add(page, g)

        g2 = Adw.PreferencesGroup(title="Style", description="“Keep current” leaves that part exactly as it is on your desktop.")
        keep = [(None, "Keep current")]
        self._combo(g2, "Plasma style", keep + [(s, s) for s in core.plasma_styles()], d.get("plasma_style"), setter("plasma_style"),
                    subtitle="Panels and popups. “default” = Breeze, follows the colour scheme")
        self._combo(g2, "Icons", keep + [(s, s) for s in core.icon_themes()], d.get("icons"), setter("icons"))
        self._combo(g2, "Cursor", keep + [(s, s) for s in core.cursor_themes()], d.get("cursor"), setter("cursor"))
        decs = core.decorations()
        cur = d.get("decoration")
        dec_items = keep + [((lib, th), nm) for lib, th, nm in decs]
        if cur and tuple(cur) not in [v for v, _ in dec_items]:
            dec_items.append((tuple(cur), cur[1].replace("__aurorae__svg__", "")))
        self._combo(g2, "Window borders", dec_items, tuple(cur) if cur else None, lambda v: setter("decoration")(list(v) if v else None))
        self._add(page, g2)
        self._add(page, self._system_group())
        self._mark_mode()

    def _system_group(self):
        state = self.work.data.get("system")
        g = Adw.PreferencesGroup(title=core.PARTS["system"][0], description=(
            "Saved in this preset, along with window effects and the Konsole profile." if state else
            "Not saved in this preset. Applying it leaves them as they are."))
        for what, value in details.summary(state, self.work.path) if state else []:
            r = Adw.ActionRow(title=what, subtitle=GLib.markup_escape_text(value))
            r.add_css_class("property")
            g.add(r)
        bx = Gtk.Box(spacing=8, margin_top=8, halign=Gtk.Align.START)
        take = Gtk.Button()
        take.set_child(Adw.ButtonContent(icon_name="view-refresh-symbolic" if state else "document-save-symbolic",
                                         label="Replace with my current ones" if state else "Save my current ones here"))
        take.connect("clicked", lambda *_: self._take_system())
        bx.append(take)
        if state:
            rem = Gtk.Button()
            rem.set_child(Adw.ButtonContent(icon_name="user-trash-symbolic", label="Stop saving them"))
            rem.add_css_class("destructive-action")
            rem.connect("clicked", lambda *_: self._set_system(None))
            bx.append(rem)
        g.add(bx)
        return g

    def _take_system(self):
        bg(details.capture, lambda state, err: self.win.toast(f"Could not read your settings: {err}") if err else self._set_system(state))

    def _set_system(self, state):
        """The files that belong to it are only copied or removed when the preset is saved."""
        self.new_system = bool(state)
        if state:
            self.work.data["system"] = state
        else:
            self.work.data.pop("system", None)
        self.changed()
        self._fill_look()

    def _save_system(self):
        if self.new_system or not self.work.data.get("system"):
            shutil.rmtree(self.work.path / "system", ignore_errors=True)
        if self.new_system:
            self.work.data["system"] = details.capture(self.work.path)
            details.for_preset(self.work, watch.before())
            self.new_system = False

    def _global_theme_group(self, d):
        themes = core.global_themes()
        g = Adw.PreferencesGroup(title="Global theme",
                                 description="A complete theme from System Settings: colours, icons, cursor, window borders and, "
                                             "for some themes, a panel layout (WhiteSur: top bar with a global menu and a dock).")
        items = [(None, "None: pick the parts below")] + sorted(((k, v["name"]) for k, v in themes.items()), key=lambda x: x[1].lower())
        lay = Adw.SwitchRow(title="Use its panel layout", active=bool(d.get("global_layout")))

        def describe():
            gt = d.get("global_theme")
            info = themes.get(gt or "")
            has = bool(info and info["has_layout"])
            lay.set_sensitive(has)
            if not gt:
                lay.set_subtitle("Choose a global theme first")
            elif not has:
                lay.set_subtitle("This theme has no panel layout")
            else:
                summ = core.parse_lnf_layout(gt) or {"panels": []}
                parts = []
                for p in summ["panels"]:
                    kind = "dock" if p.get("fit") else "bar"
                    names = [w["name"] for w in p["widgets"] if w["name"] != "Spacer"]
                    parts.append(f"{p['location']} {kind}: " + ", ".join(names))
                lay.set_subtitle(GLib.markup_escape_text(
                    "Replaces your panels and desktop widgets. " + " · ".join(parts)))

        def on_theme(v):
            d["global_theme"] = v
            if v:   # take over the parts the theme sets, so the preview and the rows below match it
                d.update(core.global_theme_defaults(v))
            else:
                d["global_layout"] = False
            self.changed(layout=True)
            GLib.idle_add(lambda: (self._fill_look(), hasattr(self, "layout_page") and self._fill_layout(), False)[2])

        self._combo(g, "Theme", items, d.get("global_theme"), on_theme)
        lay.connect("notify::active", lambda r, _: (d.__setitem__("global_layout", r.get_active()), self.changed(layout=True),
                                                    hasattr(self, "layout_page") and self._fill_layout()))
        g.add(lay)
        describe()
        return g

    # ------------------------------------------------------------------ terminal page
    def _build_terminal(self):
        self.term_page = self._page("terminal", "Terminal", "utilities-terminal-symbolic")
        self._fill_terminal()

    def _clear(self, page):
        for g in list(getattr(page, "_groups", [])):
            page.remove(g)
        page._groups = []

    def _add(self, page, g):
        page.add(g)
        page._groups = getattr(page, "_groups", []) + [g]

    def _raw_banner(self, page, what, on_convert):
        g = Adw.PreferencesGroup()
        st = Adw.StatusPage(icon_name="document-save-symbolic", title=f"Your own {what}, saved as-is",
                            description=f"This preset restores the exact {what} files it captured. "
                                        "Make it editable to pick colours, fonts and styles here instead.")
        st.add_css_class("compact")
        b = Gtk.Button(label="Make editable", halign=Gtk.Align.CENTER)
        b.add_css_class("pill")
        b.add_css_class("suggested-action")
        b.connect("clicked", lambda *_: on_convert())
        st.set_child(b)
        g.add(st)
        self._add(page, g)

    def _fill_terminal(self):
        page = self.term_page
        self._clear(page)
        t = self.work.data["terminal"]
        if t.get("mode") == "raw":
            def conv():
                t["mode"] = "generated"
                t.setdefault("colors", palettes.palette_copy("night"))
                self.changed()
                self._fill_terminal()
            self._raw_banner(page, "kitty config", conv)
            return
        g = Adw.PreferencesGroup(title="Colour palette", description="Start from a palette, then fine-tune below.")
        fb = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3, min_children_per_line=2,
                         column_spacing=6, row_spacing=6, homogeneous=True)
        self.pal_buttons = {}
        for pid, pal in palettes.all_palettes().items():
            b = Gtk.Button(tooltip_text=pal["name"])
            b.add_css_class("flat")
            b.add_css_class("palette-btn")
            b.set_child(Swatch(pal))
            b.connect("clicked", lambda _b, p=pid: self._set_palette(p))
            fb.append(Adw.Clamp(maximum_size=150, tightening_threshold=150, child=b))
            self.pal_buttons[pid] = b
        g.add(fb)
        self._add(page, g)
        self._mark_palette()

        c = t["colors"]
        g2 = Adw.PreferencesGroup(title="Fine-tune colours")
        for key, title in (("background", "Background"), ("foreground", "Text"), ("accent", "Accent (tabs, borders, prompt)"),
                           ("cursor", "Cursor")):
            self._color_row(g2, title, lambda k=key: c.get(k, c["foreground"]), lambda v, k=key: (c.__setitem__(k, v), c.__setitem__("name", "Custom")))
        self._add(page, g2)

        g3 = Adw.PreferencesGroup(title="Text and window")
        fonts = core.monospace_fonts()
        if t["font"] not in fonts:
            fonts.insert(0, t["font"])
        self._combo(g3, "Font", [(f, f) for f in fonts], t["font"], lambda v: (t.__setitem__("font", v), self.changed()))
        for key, title, lo, hi, step, dig, sub in (
                ("size", "Font size", 8, 24, 0.5, 1, None),
                ("opacity", "Opacity", 0.3, 1, 0.02, 2, "Lower = more see-through, all the time"),
                ("padding", "Padding", 0, 40, 1, 0, "Space between text and the window edge")):
            row = Adw.SpinRow.new_with_range(lo, hi, step)
            row.set_title(title)
            if sub:
                row.set_subtitle(sub)
            row.set_digits(dig)
            row.set_value(t.get(key, lo))
            row.connect("notify::value", lambda r, _, k=key, d=dig: (t.__setitem__(k, round(r.get_value(), d) if d else int(r.get_value())), self.changed()))
            g3.add(row)
        bl = Adw.SwitchRow(title="Blur behind the terminal", active=bool(t.get("blur")),
                           subtitle="KWin blurs whatever is behind the terminal. Over a dark wallpaper or window that can "
                                    "look almost solid; turn it off to see through clearly")
        bs = Adw.SpinRow.new_with_range(1, 15, 1)
        bs.set_title("Blur strength")
        bs.set_subtitle("Lower = clearer. This is KWin's blur, so it also changes other blurred windows and panels; "
                        "a preset only changes it once you edit it here")
        bs.set_value(t.get("kwin_blur", core.blur_strength_state()))
        bs.set_sensitive(bl.get_active())
        bl.connect("notify::active", lambda r, _: (t.__setitem__("blur", 24 if r.get_active() else 0),
                                                   bs.set_sensitive(r.get_active()), self.changed()))
        bs.connect("notify::value", lambda r, _: (t.__setitem__("kwin_blur", int(r.get_value())), self.changed()))
        g3.add(bl)
        g3.add(bs)
        tr = Adw.SwitchRow(title="Cursor trail", subtitle="A short glowing tail when the cursor jumps", active=t.get("cursor_trail", True))
        tr.connect("notify::active", lambda r, _: (t.__setitem__("cursor_trail", r.get_active()), self.changed()))
        g3.add(tr)
        self._combo(g3, "Tab style", [("powerline", "Rounded"), ("slant", "Slanted"), ("fade", "Fade"), ("separator", "Simple"), ("hidden", "Hidden")],
                    t.get("tabs", "powerline"), lambda v: (t.__setitem__("tabs", v), self.changed()))
        self._add(page, g3)
        self._add(page, self._window_shape_group(t))
        self._add(page, self._moving_group(t))

    def _moving_group(self, t):
        """See-through and wobbly while moving. KWin settings: a preset only carries them once edited here."""
        g = Adw.PreferencesGroup(title="Moving windows",
                                 description="Done by KWin, so these apply to every window, not just kitty. A preset only "
                                             "changes them once you edit them here; until then it leaves yours as they are.")
        mv = Adw.SpinRow.new_with_range(10, 100, 5)
        mv.set_title("Opacity while moving")
        mv.set_subtitle("How see-through a window is while you drag or resize it, in %. 100 = no change")
        mv.set_digits(0)
        mv.set_value(t.get("move_opacity", core.moving_state()))
        mv.connect("notify::value", lambda r, _: (t.__setitem__("move_opacity", int(r.get_value())), self.changed()))
        g.add(mv)

        w = dict(t.get("wobbly") or core.wobbly_state())
        busy = [False]
        on = Adw.SwitchRow(title="Wobbly windows", subtitle="Windows bend and wobble like jelly while you move them",
                           active=w["on"])
        g.add(on)
        names = [n for n, *_ in core.WOBBLY_SETS] + ["Custom"]
        lvl = Adw.ComboRow(title="Wobbliness", model=Gtk.StringList.new(names))
        lvl.set_selected(5 if w["advanced"] else w["level"])
        g.add(lvl)
        spins = {}
        for key, title, lo, hi, sub in (("stiffness", "Stiffness", 1, 50, "Lower = floppier"),
                                        ("drag", "Drag", 50, 99, "Higher = keeps wobbling longer"),
                                        ("move_factor", "Move factor", 1, 50, "How far the window lags behind the pointer")):
            r = Adw.SpinRow.new_with_range(lo, hi, 1)
            r.set_title(title)
            r.set_subtitle(sub)
            r.set_value(w[key])
            g.add(r)
            spins[key] = r
        mw = Adw.SwitchRow(title="Wobble when moving", active=w["move"])
        rw = Adw.SwitchRow(title="Wobble when resizing", active=w["resize"])
        g.add(mw)
        g.add(rw)

        def refresh():
            for r in (lvl, mw, rw, *spins.values()):
                r.set_sensitive(w["on"])
            for r in spins.values():
                r.set_visible(w["advanced"])

        def store():
            if busy[0]:
                return
            t["wobbly"] = dict(w)
            self.changed()
            refresh()

        def on_level(*_):
            if busy[0]:
                return
            i = lvl.get_selected()
            w["advanced"] = i >= len(core.WOBBLY_SETS)
            if not w["advanced"]:
                _, w["stiffness"], w["drag"], w["move_factor"] = core.WOBBLY_SETS[i]
                w["level"] = i
                busy[0] = True
                for k, r in spins.items():
                    r.set_value(w[k])
                busy[0] = False
            store()

        def on_spin(key, r):
            w[key] = int(r.get_value())
            store()

        on.connect("notify::active", lambda r, _: (w.__setitem__("on", r.get_active()), store()))
        lvl.connect("notify::selected", on_level)
        for k, r in spins.items():
            r.connect("notify::value", lambda r, _, k=k: on_spin(k, r))
        mw.connect("notify::active", lambda r, _: (w.__setitem__("move", r.get_active()), store()))
        rw.connect("notify::active", lambda r, _: (w.__setitem__("resize", r.get_active()), store()))
        refresh()
        return g

    def _window_shape_group(self, t):
        g = Adw.PreferencesGroup(title="Window shape",
                                 description="kitty can't round its own window. Corners come from KDE: from the window theme when the "
                                             "title bar is on, or from the Rounded Corners effect, which works with or without it.")
        tb = Adw.SwitchRow(title="Title bar", subtitle="Close, minimize and maximize buttons from your window theme",
                           active=t.get("titlebar", False))
        g.add(tb)
        rnd = Adw.SwitchRow(title="Rounded corners", active=t.get("rounded", False))
        g.add(rnd)
        rad = Adw.SpinRow.new_with_range(0, 40, 1)
        rad.set_title("Corner radius")
        rad.set_subtitle("In pixels. Applies to every window, not just kitty")
        rad.set_value(t.get("radius", 12))
        g.add(rad)
        bw = Adw.SpinRow.new_with_range(0, 8, 1)
        bw.set_title("Border")
        bw.set_value(int(t.get("border", 0) or 0))
        g.add(bw)
        bc_row = Adw.ActionRow(title="Border colour")
        bc_btn = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), valign=Gtk.Align.CENTER)
        bc_btn.set_rgba(rgba(t.get("border_color") or t["colors"].get("accent", t["colors"]["color4"])))
        bc_reset = Gtk.Button(label="Use accent", valign=Gtk.Align.CENTER)
        bc_reset.add_css_class("flat")
        bc_row.add_suffix(bc_reset)
        bc_row.add_suffix(bc_btn)
        g.add(bc_row)

        def border_refresh():
            width = int(bw.get_value())
            bc_row.set_sensitive(width > 0)
            bc_reset.set_visible(bool(t.get("border_color")))
            eng = core.border_engine(t)
            if eng is None:
                bw.set_subtitle("Width in pixels. 0 = no border")
            elif eng == "effect":
                bw.set_subtitle("Drawn by the Rounded Corners effect, follows the curve. Applies to every window")
            else:
                bw.set_subtitle("Drawn by kitty around its window, square corners" +
                                ("" if not t.get("rounded") else ". A rounded border needs the Rounded Corners effect, see below"))

        def on_bc(b, _):
            new = rgba_hex(b.get_rgba())
            if t.get("border_color") is None and new == t["colors"].get("accent", t["colors"]["color4"]):
                return   # set by "Use accent", not by the user
            t["border_color"] = new
            border_refresh()
            self.changed()

        def on_reset(*_):
            t["border_color"] = None
            bc_btn.set_rgba(rgba(t["colors"].get("accent", t["colors"]["color4"])))
            border_refresh()
            self.changed()
        bw.connect("notify::value", lambda r, _: (t.__setitem__("border", int(r.get_value())), border_refresh(), self.changed()))
        bc_btn.connect("notify::rgba", on_bc)
        bc_reset.connect("clicked", on_reset)
        border_refresh()

        def refresh():
            on, bar, effect = rnd.get_active(), tb.get_active(), core.corners_ready()
            rad.set_sensitive(on and effect)
            if effect:
                rnd.set_subtitle("Uses the KWin Rounded Corners effect")
            elif on and bar:
                rnd.set_subtitle("Your window theme rounds the title bar corners. All four corners and a custom radius need the Rounded Corners effect, see below")
            elif on:
                rnd.set_subtitle("Without a title bar this needs the Rounded Corners effect, see below")
            else:
                rnd.set_subtitle("Square corners")
        tb.connect("notify::active", lambda r, _: (t.__setitem__("titlebar", r.get_active()), refresh(), self.changed()))
        rnd.connect("notify::active", lambda r, _: (t.__setitem__("rounded", r.get_active()), refresh(), border_refresh(), self.changed()))
        rad.connect("notify::value", lambda r, _: (t.__setitem__("radius", int(r.get_value())), self.changed()))
        refresh()

        # what to do when KWin can't run the effect: not installed, or built for another KWin version
        fx = Adw.ActionRow(title="Rounded corners don't work yet", subtitle_selectable=True)
        fx.add_prefix(Gtk.Image(icon_name="dialog-information-symbolic"))
        fx_copy = icon_button("edit-copy-symbolic", "Copy command",
                              lambda: (self.get_clipboard().set(core.corners_install_cmd()), self.win.toast("Command copied")))
        fx_get = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text="Opens a terminal that runs the command (asks for your password)")
        fx_get.connect("clicked", lambda *_: self.win.get_corners())
        fx_page = Gtk.LinkButton(uri=core.CORNERS_URL, label="Project page", valign=Gtk.Align.CENTER)
        for w in (fx_copy, fx_get, fx_page):
            fx.add_suffix(w)
        g.add(fx)
        warn = Adw.ActionRow(title="Note for image-based systems",
                             subtitle="Reboot after installing the effect. It is built for one KWin version: if an update ships a newer "
                                      "KWin before the effect is rebuilt, the update stops until it catches up. "
                                      "Undo with: rpm-ostree uninstall kwin-effect-roundcorners")
        warn.add_prefix(Gtk.Image(icon_name="dialog-warning-symbolic"))
        g.add(warn)

        def fx_refresh():
            state = core.corners_status()[0]
            get = state in ("missing", "outdated")
            cmd = core.corners_install_cmd() if get else None
            fx.set_visible(state != "ready")
            warn.set_visible(get and core.package_manager() == "ostree")
            fx.set_subtitle(GLib.markup_escape_text(core.corners_problem() + "." + (
                f"\n{cmd}" if cmd else " There is no package for this system, install it from the project page." if get else "")))
            fx_get.set_label("Rebuild…" if state == "outdated" else "Install…")
            fx_copy.set_visible(bool(cmd))
            fx_get.set_visible(bool(cmd))
            fx_page.set_visible(get and not cmd)
        fx_refresh()
        self.corners_changed = lambda: (fx_refresh(), refresh(), border_refresh(), self.dprev.queue_draw(), self.tprev.queue_draw())
        return g

    def _mark_palette(self):
        base = self.work.data["terminal"]["colors"].get("base")
        for pid, b in self.pal_buttons.items():
            (b.add_css_class if pid == base else b.remove_css_class)("selected")

    def _set_palette(self, pid):
        self.work.data["terminal"]["colors"] = palettes.palette_copy(pid)
        self.changed()
        self._fill_terminal()

    # ------------------------------------------------------------------ shell page
    def _build_shell(self):
        self.shell_page = self._page("shell", "Prompt", "utilities-terminal-symbolic")
        self._fill_shell()

    def _fill_shell(self):
        page = self.shell_page
        self._clear(page)
        sh = self.work.data["shell"]
        if sh.get("mode") == "raw":
            def conv():
                sh["mode"] = "generated"
                self.changed()
                self._fill_shell()
            self._raw_banner(page, "shell config", conv)
            return
        g = Adw.PreferencesGroup(title="Prompt", description="The line you type commands on. Colours follow the terminal palette.")
        self._combo(g, "Style", [("minimal", "Minimal: folder and git only"), ("lean", "Lean: one line with logo"),
                                 ("informative", "Informative: user, git, language versions"), ("two-line", "Two lines: framed")],
                    sh.get("prompt", "informative"), lambda v: (sh.__setitem__("prompt", v), self.changed()))
        for key, title, sub in (("show_user", "Show user name", None), ("os_icon", "Show system logo", "Your distro logo as an icon (CachyOS/Arch, Fedora/Bazzite…), no emoji")):
            r = Adw.SwitchRow(title=title, active=sh.get(key, True))
            if sub:
                r.set_subtitle(sub)
            r.connect("notify::active", lambda r, _, k=key: (sh.__setitem__(k, r.get_active()), self.changed()))
            g.add(r)
        self._add(page, g)
        g2 = Adw.PreferencesGroup(title="Shell")
        ok = core.find_zsh() is not None
        z = Adw.SwitchRow(title="zsh with suggestions and highlighting", active=sh.get("zsh", True),
                          subtitle="kitty opens zsh; bash stays your login shell" if ok else
                          "zsh is not installed yet. Run: " + core.install_hint("zsh"))
        z.connect("notify::active", lambda r, _: (sh.__setitem__("zsh", r.get_active()), self.changed()))
        g2.add(z)
        self._add(page, g2)

    # ------------------------------------------------------------------ fetch page
    FETCH_ABOUT = "The logo and system info that new terminals show."

    def _build_fetch(self):
        page = self.fetch_page = self._page("fetch", "Fetch", "view-list-symbolic")
        g = self.fetch_group = Adw.PreferencesGroup(title="Fetch", description=self.FETCH_ABOUT)
        self.fetch_on = Adw.SwitchRow(title="Set the fetch with this preset", subtitle="Off: applying it leaves your fetch as it is")
        self.fetch_on.connect("notify::active", self._on_fetch_switch)
        g.add(self.fetch_on)
        r = Adw.ActionRow(title="Copy from the Fetch tab", subtitle="Takes the logo and info lines you have there now")
        b = Gtk.Button(label="Copy", valign=Gtk.Align.CENTER)
        b.connect("clicked", lambda *_: self._set_fetch(fetch.load_settings()))
        r.add_suffix(b)
        g.add(r)
        page.add(g)
        self.gallery = app_ascii.Gallery(lambda: (self.work.data.get("fetch") or {}).get("logo") and self.work.data["fetch"], self._pick_fetch,
                                         "A theme sets the logo, its animation and the info lines. The Look tab has it with the matching "
                                         "wallpaper, colours and prompt.")
        page.add(self.gallery)
        self.fetch_rows = app_ascii.FetchSettings(page, self.win, self.changed)
        self._fill_fetch()

    def _fill_fetch(self):
        page, data = self.fetch_page, self.work.data
        self._clear(page)
        self.fetch_rows.clear()
        self.fetch_on.set_active(bool(data.get("fetch")))
        if not data.get("fetch"):
            return
        if data["fetch"].get("mode") == "raw":
            self._raw_banner(page, "fastfetch config", lambda: self._set_fetch(looks.fetch_of(data)))
            return
        looks.set_fetch(data, looks.fetch_of(data))     # presets from another version can lack settings
        self.fetch_rows.build(data["fetch"])

    def _set_fetch(self, s):
        looks.set_fetch(self.work.data, s)
        self._fill_fetch()
        self.changed()

    def _pick_fetch(self, change):
        s = looks.fetch_of(self.work.data)
        change(s)
        self._set_fetch(s)

    def _on_fetch_switch(self, row, _):
        data = self.work.data
        if row.get_active() == bool(data.get("fetch")):
            return      # _fill_fetch() only showed what the preset has
        if row.get_active():
            if self.fetch_off:
                data["fetch"] = self.fetch_off      # switched off a moment ago
            else:
                looks.set_fetch(data, fetch.load_settings())
        else:
            self.fetch_off = data.pop("fetch")
        self._fill_fetch()
        self.changed()

    # ------------------------------------------------------------------ layout page
    def _build_layout(self):
        self.layout_page = self._page("layout", "Panels", "view-grid-symbolic")
        self._fill_layout()

    def _fill_layout(self):
        page = self.layout_page
        self._clear(page)
        lay = self.work.data.setdefault("layout", {"captured": False})
        dsk = self.work.data["desktop"]
        if dsk.get("global_theme") and dsk.get("global_layout"):
            name = core.global_themes().get(dsk["global_theme"], {}).get("name", dsk["global_theme"])
            summ = core.parse_lnf_layout(dsk["global_theme"]) or {"panels": []}
            g = Adw.PreferencesGroup(title=f"Panels from {name}",
                                     description="This preset uses the global theme's panel layout (Look tab). Applying it replaces "
                                                 "your panels and desktop widgets; a restore point is saved first. Afterwards you can "
                                                 "tweak the panels in Plasma and save them here with “Save my current panels”.")
            for p in summ["panels"]:
                names = [w["name"] for w in p["widgets"] if w["name"] != "Spacer"]
                kind = "Dock" if p.get("fit") else "Bar"
                r = Adw.ActionRow(title=f"{kind} at the {p['location']}", subtitle=GLib.markup_escape_text(" · ".join(names)))
                r.add_prefix(Gtk.Image(icon_name="view-dual-symbolic"))
                g.add(r)
            b = Gtk.Button(halign=Gtk.Align.START, margin_top=8)
            b.set_child(Adw.ButtonContent(icon_name="view-refresh-symbolic", label="Save my current panels instead"))
            b.connect("clicked", lambda *_: self._capture_layout())
            g.add(b)
            self._add(page, g)
            return
        summ = self.work.layout_summary(core.screens()) if lay.get("captured") else None
        if not summ:
            g = Adw.PreferencesGroup()
            st = Adw.StatusPage(icon_name="view-grid-symbolic", title="Panels are left alone",
                                description="This preset doesn't change your taskbar, panels, desktop widgets or icon positions.\n\n"
                                            "To save them: arrange everything in Plasma first (right-click the desktop → Enter Edit Mode), "
                                            "then press the button.")
            st.add_css_class("compact")
            b = Gtk.Button(label="Save my current panels and widgets here", halign=Gtk.Align.CENTER)
            b.add_css_class("pill")
            b.add_css_class("suggested-action")
            b.connect("clicked", lambda *_: self._capture_layout())
            st.set_child(b)
            g.add(st)
            self._add(page, g)
            return
        when = lay.get("captured_at", "")[:16].replace("T", " ")
        g = Adw.PreferencesGroup(title="Panels and taskbars", description=f"Saved {when}" if when else None)
        for p in summ["panels"]:
            names = [w["name"] for w in p["widgets"] if w["name"] != "Spacer"]
            r = Adw.ActionRow(title=f"{p['location'].title()} panel on screen {p['screen'] + 1}",
                              subtitle=GLib.markup_escape_text(" · ".join(names)) + f"\n{p['thickness']} px{' · floating' if p['floating'] else ''}")
            r.add_prefix(Gtk.Image(icon_name="view-dual-symbolic"))
            g.add(r)
        if not summ["panels"]:
            g.add(Adw.ActionRow(title="No panels"))
        self._add(page, g)
        g2 = Adw.PreferencesGroup(title="Desktop widgets")
        for dsk in summ["desktops"]:
            own = [core.plugin_name("plasmoids", dsk["own"], self.work.path)] if dsk["own"] else []     # a desktop that isn't KDE's
            names = own + [w["name"] for w in dsk["widgets"]]
            r = Adw.ActionRow(title=f"Screen {dsk['screen'] + 1}", subtitle=GLib.markup_escape_text(" · ".join(names)) if names else "No widgets")
            r.add_prefix(Gtk.Image(icon_name="video-display-symbolic"))
            g2.add(r)
        icons = self.work.desktop_icons()
        r = Adw.ActionRow(title="Desktop icons", subtitle=GLib.markup_escape_text(f"{len(icons)} saved: " + ", ".join(icons[:6])) if icons else "None on the desktop")
        r.add_prefix(Gtk.Image(icon_name="user-desktop-symbolic"))
        g2.add(r)
        self._add(page, g2)
        g3 = Adw.PreferencesGroup(title="Options")
        kw = Adw.SwitchRow(title="Include window manager settings", subtitle="Tiling, effects, virtual desktops (kwinrc)",
                           active=lay.get("kwin", False))
        kw.connect("notify::active", lambda r, _: (lay.__setitem__("kwin", r.get_active()), self.changed()))
        g3.add(kw)
        bx = Gtk.Box(spacing=8, margin_top=8, halign=Gtk.Align.START)
        upd = Gtk.Button()
        upd.set_child(Adw.ButtonContent(icon_name="view-refresh-symbolic", label="Replace with current layout"))
        upd.connect("clicked", lambda *_: self._capture_layout())
        rem = Gtk.Button()
        rem.set_child(Adw.ButtonContent(icon_name="user-trash-symbolic", label="Stop saving panels in this preset"))
        rem.add_css_class("destructive-action")
        rem.connect("clicked", lambda *_: self._remove_layout())
        bx.append(upd)
        bx.append(rem)
        g3.add(bx)
        self._add(page, g3)

    def _capture_layout(self):
        def work():
            core.capture_layout(self.work.path)
        def done(_, err):
            if err:
                self.win.toast(f"Could not save layout: {err}")
                return
            lay = self.work.data.setdefault("layout", {})
            lay.update({"captured": True, "captured_at": datetime.now().isoformat(timespec="seconds")})
            self.work.data["desktop"]["global_layout"] = False   # the saved panels win from now on
            self._fill_look()
            self.work.data["screens"] = core.screens()
            self.changed(layout=True)
            self._fill_layout()
            self.win.toast("Current panels and widgets saved into this preset")
        bg(work, done)

    def _remove_layout(self):
        shutil.rmtree(self.work.path / "layout", ignore_errors=True)
        self.work.data["layout"] = {"captured": False, "kwin": False}
        self.changed(layout=True)
        self._fill_layout()

    # ------------------------------------------------------------------ save / leave
    def save(self, apply=False):
        try:
            self._save_system()
        except OSError as e:
            self.win.toast(f"Could not save the fonts and sounds: {e}", timeout=8)
        self.orig.data = copy.deepcopy(self.work.data)      # the open tabs go on changing work.data
        self.orig.save()
        self.dirty = False
        self.title.set_subtitle("Saved")
        self.win.render_preview(self.orig)
        if apply:
            self.win.ask_apply(self.orig)
        else:
            self.win.toast(f"“{self.orig.name}” saved")

    def on_back(self):
        if not self.dirty:
            self.win.close_editor()
            return
        dlg = Adw.AlertDialog(heading="Save changes?", body="You changed this preset. Save before leaving?")
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("discard", "Discard")
        dlg.add_response("save", "Save")
        dlg.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("save")
        def resp(d, r):
            if r == "save":
                self.save()
                self.win.close_editor()
            elif r == "discard":
                self.win.close_editor()
        dlg.connect("response", resp)
        dlg.present(self.win)


# ====================================================================== main window
class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Rice Studio", default_width=1440, default_height=920)
        self.set_size_request(900, 600)
        self.toasts = Adw.ToastOverlay()
        self.nav = Adw.NavigationView()
        self.toasts.set_child(self.nav)
        self.set_content(self.toasts)
        self.busy = False

        for name, cb in (("duplicate", self.on_duplicate), ("delete", self.on_delete), ("rename", self.on_rename),
                         ("open-folder", self.on_open_folder)):
            a = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            a.connect("activate", lambda a, v, cb=cb: cb(v.get_string()))
            self.add_action(a)

        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        self.stack = Adw.ViewStack()
        hb.set_title_widget(Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE))
        snap = Gtk.Button(tooltip_text="Save your desktop exactly as it is now as a new preset")
        snap.set_child(Adw.ButtonContent(icon_name="camera-photo-symbolic", label="Save current desktop"))
        snap.connect("clicked", lambda *_: self.ask_snapshot())
        hb.pack_start(snap)
        new = Gtk.Button(tooltip_text="Create a new preset to customize")
        new.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label="New"))
        new.connect("clicked", lambda *_: self.new_preset())
        hb.pack_start(new)
        look = Gio.SimpleAction.new_stateful("terminal-look", None, GLib.Variant.new_boolean(skin.enabled()))
        look.connect("change-state", self._on_look)
        self.add_action(look)
        chk = Gio.SimpleAction.new("check-updates", None)
        chk.connect("activate", lambda *_: self.check_updates())
        self.add_action(chk)
        auto = Gio.SimpleAction.new_stateful("update-check", None, GLib.Variant.new_boolean(update.auto_check()))
        auto.connect("change-state", lambda a, v: (a.set_state(v), update.set_auto_check(v.get_boolean())))
        self.add_action(auto)
        menu = Gio.Menu()
        menu.append("Terminal look", "win.terminal-look")
        upd = Gio.Menu()
        upd.append("Check for updates", "win.check-updates")
        upd.append("Check for updates at start", "win.update-check")
        v = update.installed()
        upd.append(f"Version {update.short(v.get('commit'))}" + (f" ({v['branch']})" if v.get("branch") else ""), "win.none")
        menu.append_section(None, upd)
        hb.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu"))
        tv.add_top_bar(hb)
        self.banner = Adw.Banner(title="", use_markup=False)
        tv.add_top_bar(self.banner)
        self.update_info = None
        self.upd_banner = Adw.Banner(title="", use_markup=False, button_label="Update…")
        self.upd_banner.connect("button-clicked", lambda *_: self.ask_update())
        tv.add_top_bar(self.upd_banner)
        self.fx_banner = Adw.Banner(title="", use_markup=False)
        self.fx_banner.connect("button-clicked", lambda *_: self.get_corners())
        tv.add_top_bar(self.fx_banner)
        self.look_banner = Adw.Banner(title="", use_markup=False, button_label="Choose…")
        self.look_banner.connect("button-clicked", lambda *_: self.ask_look())
        tv.add_top_bar(self.look_banner)
        if webapp.WebKit is None and webapp.install_hint():
            cmd = webapp.install_hint()
            web = Adw.Banner(title=f"Rice Studio has a new window. It needs WebKitGTK: {cmd}", use_markup=False, button_label="Copy command", revealed=True)
            web.connect("button-clicked", lambda *_: (self.get_clipboard().set(cmd), self.toast("Copied. Run it in a terminal, then open Rice Studio again.")))
            tv.add_top_bar(web)
        self.editor = self.corners = self.shown = None
        self.connect("notify::is-active", lambda *_: self.is_active() and (self.check_corners(), self.check_look()))
        tv.set_content(self.stack)

        # presets
        self.presets_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.stack.add_titled_with_icon(self.presets_box, "presets", "Presets", "view-grid-symbolic")
        # restore points
        self.restore_page = Adw.PreferencesPage()
        self.stack.add_titled_with_icon(self.restore_page, "restore", "Restore points", "document-revert-symbolic")
        # schedule
        self.sched_page = Adw.PreferencesPage()
        self.stack.add_titled_with_icon(self.sched_page, "schedule", "Schedule", "alarm-symbolic")
        # live ASCII wallpapers and the fastfetch configurator
        app_ascii.install_css()
        self.live_page = app_ascii.LivePage(self)
        self.stack.add_titled_with_icon(self.live_page, "live", "Live wallpaper", "video-display-symbolic")
        self.fetch_page = app_ascii.FetchPage(self)
        self.stack.add_titled_with_icon(self.fetch_page, "fetch", "Fetch", "utilities-terminal-symbolic")
        self.stack.connect("notify::visible-child-name", lambda *_: self._on_tab())

        home = Adw.NavigationPage(title="Rice Studio", tag="home", child=tv)
        self.nav.add(home)

        spinner = Adw.StatusPage(title="Getting things ready", description="Saving a snapshot of your current desktop as “My desktop (original)”…")
        spinner.set_paintable(Adw.SpinnerPaintable.new(spinner))
        self.presets_box.append(spinner)
        bg(core.ensure_builtins, lambda _, e: self._after_init(e))

    # ------------------------------------------------------------------ basics
    def _on_look(self, action, value):
        action.set_state(value)
        skin.apply(value.get_boolean(), save=True)

    def toast(self, msg, button=None, cb=None, timeout=4):
        t = Adw.Toast(title=msg, timeout=timeout, use_markup=False)
        if button:
            t.set_button_label(button)
            t.connect("button-clicked", lambda *_: cb())
        self.toasts.add_toast(t)

    def _after_init(self, err):
        if err:
            self.toast(f"Setup problem: {err}")
        missing = [p for p in core.list_presets() if not p.preview]
        def work():
            for p in missing:
                render.render_preview_png(p, p.path / "preview.png")
        bg(work, lambda *_: (self.refresh(), self.check_look(), self._debug_open()))
        if os.environ.get("RICE_STUDIO_SHOT"):
            return
        bg(lambda: watch.set_up(core.launcher_path()))
        if update.auto_check():
            GLib.timeout_add_seconds(3, lambda: (self.check_updates(quiet=True), False)[1])

    # ------------------------------------------------------------------ rounded corners effect
    def check_corners(self):
        """A KWin update stops the effect until it is built again. Checked whenever the window gets the focus, so it
        also notices a rebuild as soon as its terminal is closed."""
        def done(res, err):
            if err:
                return
            state, on = res
            self.fx_banner.set_title("Rounded corners start after you log out and back in" if state == "relogin" else
                                     "Rounded corners are off: after a KWin update their effect has to be built again")
            self.fx_banner.set_button_label("Rebuild…" if state == "outdated" else None)
            self.fx_banner.set_revealed(on and state in ("outdated", "relogin"))
            if self.editor and state != self.corners:
                self.editor.corners_changed()
            self.corners = state
        bg(lambda: (core.corners_status()[0], core.corners_state()[0]), done)

    def get_corners(self):
        """Install or rebuild the effect in a terminal: it needs the password, and AUR helpers show what they build."""
        cmd = f"{shlex.quote(core.launcher_path())} corners --yes; echo; read -p 'Press Enter to close' _"
        for term in (["kitty"], ["konsole", "-e"]):
            if shutil.which(term[0]):
                subprocess.Popen(term + ["sh", "-c", cmd], start_new_session=True)
                return
        self.toast("No terminal found. Run “rice-studio corners” in one")

    # ------------------------------------------------------------------ a look from outside
    def check_look(self, again=True):
        """Has something else, like the installer of another rice, changed the look? Checked whenever the window gets the
        focus. While settings are still changing it waits and looks again."""
        if self.busy:
            return
        def work():
            still = watch.quiet()
            if still:
                watch.check(lambda m: None)
            return still, watch.outside(), core.current_preset_id()
        def done(res, err):
            if err or self.busy:
                return
            still, look, current = res
            new = bool(look and not look.data.get("seen"))
            if new:
                self.look_banner.set_title(f"Your desktop has a new look from outside Rice Studio: {look.name}")
            self.look_banner.set_revealed(new)
            if current != self.shown:
                self.refresh()
            if not still and again:
                GLib.timeout_add_seconds(40, lambda: (self.check_look(again=False), False)[1])
        bg(work, done)

    def ask_look(self):
        look = watch.outside()
        if not look or self.busy:
            self.look_banner.set_revealed(False)
            return
        since = datetime.fromisoformat(look.data["since"])
        dlg = Adw.AlertDialog(heading=f"{look.name} is in use", body=(
            f"It was set up outside Rice Studio on {since:%A %d %B, %H:%M}. How your desktop was before that is saved as a restore point.\n\n"
            "Saved as a preset, you can switch between both looks at any time. Going back doesn't uninstall anything."))
        for rid, text in (("later", "Not now"), ("back", "Go back to how it was"), ("keep", "Keep it, don't ask again"), ("save", "Save as a preset…")):
            dlg.add_response(rid, text)
        dlg.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("save")
        dlg.set_close_response("later")
        def resp(d, r):
            if r == "save":
                self.ask_snapshot(look.name)
            elif r == "keep":
                bg(watch.keep, lambda *_: self.check_look(again=False))
            elif r == "back":
                point = core.BACKUPS / (look.data.get("from") or "-")
                self.do_apply(core.Preset(point) if point.exists() else look.point, list(core.PARTS),
                              label_done=f"Back to how it was before {look.name}")
        dlg.connect("response", resp)
        dlg.present(self)

    # ------------------------------------------------------------------ updates from GitHub
    def check_updates(self, quiet=False):
        def done(info, err):
            if err:
                if not quiet:
                    self.toast(f"Couldn't check for updates: {err}", timeout=8)
                return
            self.update_info = info
            if info["available"]:
                n = len(info["changes"])
                self.upd_banner.set_title("A new version of Rice Studio is on GitHub" + (f" ({n} change{'s' if n != 1 else ''})" if n else ""))
                self.upd_banner.set_button_label("Update…")
                self.upd_banner.set_revealed(True)
            elif not quiet:
                self.toast(f"Rice Studio is up to date ({update.short(info['current'])} on {info['branch']})")
        bg(update.check, done)

    def ask_update(self):
        info = self.update_info
        if not info:
            return
        ch = info["changes"]
        body = f"{update.short(info['current'])} → {update.short(info['latest'])} on {info['branch']}"
        if ch:
            body += "\n\n" + "\n".join("• " + c for c in ch[:12]) + (f"\n…and {len(ch) - 12} more" if len(ch) > 12 else "")
        dlg = Adw.AlertDialog(heading="Update Rice Studio?", body=body)
        dlg.add_response("cancel", "Not now")
        dlg.add_response("update", "Update")
        dlg.set_response_appearance("update", Adw.ResponseAppearance.SUGGESTED)
        dlg.connect("response", lambda d, r: r == "update" and self.run_update())
        dlg.present(self)

    def run_update(self):
        self.upd_banner.set_title("Updating Rice Studio…")
        self.upd_banner.set_button_label(None)
        say = lambda m: GLib.idle_add(lambda: (self.upd_banner.set_title(m), False)[1])

        def done(out, err):
            if err:
                self.upd_banner.set_title(f"Update failed: {err}")
                self.upd_banner.set_button_label("Try again")
                return
            self.upd_banner.set_revealed(False)
            body = "Restart Rice Studio to use the new version."
            if update.needs_plasma_restart(out):
                body += ("\n\nThe live wallpaper plugin was updated too. A wallpaper already showing loads it after "
                         "Plasma restarts (or log out and back in).")
            dlg = Adw.AlertDialog(heading="Rice Studio updated", body=body)
            dlg.add_response("later", "Later")
            dlg.add_response("restart", "Restart now")
            dlg.set_response_appearance("restart", Adw.ResponseAppearance.SUGGESTED)
            dlg.connect("response", lambda d, r: r == "restart" and self.restart_app())
            dlg.present(self)
        bg(lambda: update.apply(self.update_info, log=say), done)

    def restart_app(self):
        app = self.get_application()
        app.restart = True        # main() starts the new version once this one has quit
        app.quit()

    def _debug_open(self):
        # RICE_STUDIO_OPEN="night:terminal" opens an editor tab, "tab:restore" a main tab (used for screenshots)
        shot = os.environ.get("RICE_STUDIO_SHOT")
        if shot:
            GLib.timeout_add(3500, lambda: (self._save_shot(shot), False)[1])
        spec = os.environ.get("RICE_STUDIO_OPEN")
        if not spec:
            return
        a, _, b = spec.partition(":")
        if a == "tab":
            self.stack.set_visible_child_name(b)
            return
        p = core.preset_by_builtin_or_id(a)
        if p:
            self.open_editor(p)
            if b:
                self.editor.stack.set_visible_child_name(b)

    def _save_shot(self, path):
        w, h = self.get_width(), self.get_height()
        pt = Gtk.WidgetPaintable.new(self)
        snap = Gtk.Snapshot()
        pt.snapshot(snap, w, h)
        node = snap.to_node()
        if node:
            self.get_renderer().render_texture(node, None).save_to_png(path)
        self.get_application().quit()

    def render_preview(self, preset):
        bg(lambda: render.render_preview_png(preset, preset.path / "preview.png"), lambda *_: self.refresh())

    def _on_tab(self):
        n = self.stack.get_visible_child_name()
        if n == "restore":
            self.fill_restore()
        elif n == "schedule":
            self.fill_schedule()
        elif n == "live":
            self.live_page.fill()
        elif n == "fetch":
            self.fetch_page.fill()

    # ------------------------------------------------------------------ presets grid
    def refresh(self):
        child = self.presets_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.presets_box.remove(child)
            child = nxt
        sc = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        clamp = Adw.Clamp(maximum_size=1500, tightening_threshold=1200)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=18, margin_bottom=24, margin_start=18, margin_end=18)
        self.shown = core.current_preset_id()
        col.append(label("Your looks", ("title-2",)))
        col.append(label("Each preset is a whole desktop: wallpapers, colours, icons, fonts, panels and widgets, terminal, prompt and fetch. "
                         "Applying one always saves a restore point first, so you can go back.", ("dim-label",), wrap=True))
        fb = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=16, row_spacing=16, max_children_per_line=5,
                         min_children_per_line=1, margin_top=12, homogeneous=True, valign=Gtk.Align.START)
        for p in core.list_presets():
            # Clamp keeps the big preview image from making every card full-width
            fb.append(Adw.Clamp(maximum_size=400, tightening_threshold=400, child=PresetCard(self, p)))
        col.append(fb)
        clamp.set_child(col)
        sc.set_child(clamp)
        self.presets_box.append(sc)

    # ------------------------------------------------------------------ actions
    def ask_apply(self, preset):
        if self.busy:
            self.toast("Still applying the previous preset…")
            return
        # what another look has changed goes back to how it was before it, also where the preset has nothing saved
        bg(lambda: (watch.before() or watch.guess(), details.new_programs(preset)),
           lambda res, err: self._ask_apply(preset, *(res or (None, []))))

    def _ask_apply(self, preset, look, programs):
        body = "A restore point of your current desktop is saved first."
        if programs:
            more = f" and {len(programs) - 4} more" if len(programs) > 5 else ""
            body += (f"\n\nIt also installs programs that are saved in it: {', '.join(programs[:4] if more else programs)}{more}. "
                     "Only apply it if you trust where it comes from.")
        dlg = Adw.AlertDialog(heading=f"Apply “{preset.name}”?", body=body)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        checks = {}
        missing, unsaved, state = core.missing_parts(preset, look), core.missing_parts(preset), preset.data.get("system")
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        for pid, (title, sub) in core.PARTS.items():
            if pid in unsaved:
                sub = "Not saved in this preset" + ("" if pid in missing else f". Goes back to how it was before {look.name}")
            elif pid == "system" and state:
                sub = " · ".join(f"{what}: {value}" for what, value in details.summary(state, preset.path))
            row = Adw.ActionRow(title=title, subtitle=GLib.markup_escape_text(sub))
            cb = Gtk.CheckButton(active=pid not in missing, valign=Gtk.Align.CENTER)
            if pid in missing:
                cb.set_sensitive(False)
                row.set_sensitive(False)
            row.add_prefix(cb)
            row.set_activatable_widget(cb)
            lb.append(row)
            checks[pid] = cb
        box.append(lb)
        dlg.set_extra_child(box)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("apply", "Apply")
        dlg.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("apply")
        def resp(d, r):
            if r == "apply":
                self.do_apply(preset, [k for k, c in checks.items() if c.get_active()])
        dlg.connect("response", resp)
        dlg.present(self)

    def do_apply(self, preset, parts, restore_point=True, label_done=None):
        self.busy = True
        self.banner.set_title(f"Applying {preset.name}…")
        self.banner.set_revealed(True)
        def log(msg):
            GLib.idle_add(lambda: (self.banner.set_title(msg), False)[1])
        def done(errors, err):
            self.busy = False
            self.banner.set_revealed(False)
            if err:
                self.toast(f"Failed: {err}", timeout=8)
            elif errors:
                self.toast(f"Applied with problems: {errors[0]}", timeout=10)
            else:
                if restore_point:
                    self.toast(label_done or f"“{preset.name}” applied", "Undo", self.undo_last, timeout=10)
                else:
                    self.toast(label_done or f"“{preset.name}” applied")
            self.refresh()
            if self.stack.get_visible_child_name() in ("restore", "fetch"):     # what these show can be different now
                self._on_tab()
            self.check_corners()
            self.check_look(again=False)
        bg(lambda: core.apply(preset, parts, log, restore_point), done)

    def undo_last(self):
        bs = core.list_backups()
        if bs:
            self.do_apply(bs[0], list(core.PARTS), restore_point=False, label_done="Back to how it was")

    def ask_snapshot(self, name=None):
        look = watch.outside()
        body = ("Saves your wallpapers, colours, icons, fonts, sounds, panels, widgets, desktop icons, fetch, kitty and shell files "
                "exactly as they are now.")
        if look and details.has_programs(look.family):
            body += f" The files of {look.name} are saved too, so the preset still works after you uninstall it."
        dlg = Adw.AlertDialog(heading="Save current desktop", body=body)
        entry = Gtk.Entry(text=name or (look.name if look else f"My setup {datetime.now():%b %d}"), activates_default=True)
        dlg.set_extra_child(entry)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("save", "Save")
        dlg.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("save")
        def resp(d, r):
            if r != "save":
                return
            name = entry.get_text().strip() or "My setup"
            def work():
                p = core.capture_current(name)
                render.render_preview_png(p, p.path / "preview.png")
                return p
            bg(work, lambda p, e: (self.toast(f"Could not save: {e}" if e else core.saved_text(p)), self.refresh(),
                                   self.check_look(again=False)))
        dlg.connect("response", resp)
        dlg.present(self)

    def new_preset(self):
        data = core.default_preset(f"New look {datetime.now():%H%M}")
        p = core.new_preset(data)
        render.render_preview_png(p, p.path / "preview.png")
        self.refresh()
        self.open_editor(p)

    def open_editor(self, preset):
        self.editor = Editor(self, preset)
        self.nav.push(self.editor)

    def close_editor(self):
        self.editor.set_can_pop(True)
        self.nav.pop()
        self.refresh()

    def _find(self, pid):
        return next((p for p in core.list_presets() if p.id == pid), None)

    def on_duplicate(self, pid):
        p = self._find(pid)
        if p:
            n = core.duplicate(p)
            self.toast(f"Created “{n.name}”")
            self.refresh()

    def on_open_folder(self, pid):
        p = self._find(pid)
        if p:
            Gtk.FileLauncher.new(Gio.File.new_for_path(str(p.path))).launch(self, None, None)

    def on_rename(self, pid):
        p = self._find(pid)
        if not p:
            return
        dlg = Adw.AlertDialog(heading="Rename preset")
        entry = Gtk.Entry(text=p.name, activates_default=True)
        dlg.set_extra_child(entry)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("ok", "Rename")
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("ok")
        def resp(d, r):
            if r == "ok" and entry.get_text().strip():
                p.data["name"] = entry.get_text().strip()
                p.save()
                self.refresh()
        dlg.connect("response", resp)
        dlg.present(self)

    def on_delete(self, pid):
        p = self._find(pid)
        if not p:
            return
        dlg = Adw.AlertDialog(heading=f"Delete “{p.name}”?",
                              body="The preset and its saved panels and configs are removed. Your desktop is not changed.")
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("del", "Delete")
        dlg.set_response_appearance("del", Adw.ResponseAppearance.DESTRUCTIVE)
        def resp(d, r):
            if r == "del":
                core.delete(p)
                self.refresh()
        dlg.connect("response", resp)
        dlg.present(self)

    # ------------------------------------------------------------------ restore points
    def _reset_page(self, page):
        for g in list(getattr(page, "_groups", [])):
            page.remove(g)
        page._groups = []

    def fill_restore(self):
        page = self.restore_page
        self._reset_page(page)
        g = Adw.PreferencesGroup(title="Restore points",
                                 description=f"Saved automatically before every apply. The newest {core.MAX_BACKUPS} are kept; starred ones are never removed.")
        bs = core.list_backups()
        if not bs:
            g.add(Adw.ActionRow(title="Nothing yet", subtitle="A restore point appears here the first time you apply a preset."))
        for b in bs:
            ts = datetime.fromisoformat(b.data["created"])
            r = Adw.ActionRow(title=GLib.markup_escape_text(b.data.get("description") or "Restore point"),
                              subtitle=ts.strftime("%A %d %B, %H:%M") + " · wallpapers, colours, panels, terminal, shell"
                              + (", fetch" if b.data.get("fetch") else "") + (", fonts and sounds" if b.data.get("system") else ""))
            star = Gtk.ToggleButton(icon_name="starred-symbolic" if b.data.get("keep") else "non-starred-symbolic",
                                    active=bool(b.data.get("keep")), valign=Gtk.Align.CENTER, tooltip_text="Keep forever")
            star.add_css_class("flat")
            def on_star(btn, b=b):
                b.data["keep"] = btn.get_active()
                b.save()
                btn.set_icon_name("starred-symbolic" if btn.get_active() else "non-starred-symbolic")
            star.connect("toggled", on_star)
            rb = Gtk.Button(valign=Gtk.Align.CENTER)
            rb.set_child(Adw.ButtonContent(icon_name="edit-undo-symbolic", label="Restore"))
            rb.connect("clicked", lambda *_, b=b: self._confirm_restore(b))
            sv = icon_button("document-save-symbolic", "Turn into a preset", lambda b=b: self._backup_to_preset(b))
            dl = icon_button("user-trash-symbolic", "Delete", lambda b=b: self._delete_point(b))
            for wdg in (star, sv, dl, rb):
                r.add_suffix(wdg)
            g.add(r)
        page.add(g)
        g2 = Adw.PreferencesGroup(title="Looks from elsewhere", description="The installer of another rice or a global theme can change your whole "
                                  "desktop. Rice Studio notices that and keeps the way back as a restore point.")
        sw = Adw.SwitchRow(title="Notice it in the background", subtitle="Off: only checked while you use Rice Studio", active=not watch.OFF.exists())
        sw.connect("notify::active", lambda r, _: bg(lambda on=r.get_active(): watch.set_up(core.launcher_path(), on)))
        g2.add(sw)
        page.add(g2)
        page._groups = [g, g2]

    def _delete_point(self, b):
        done = lambda: (core.delete(b), self.fill_restore())
        if b.id not in watch.needed():
            done()
            return
        look = watch.before()
        dlg = Adw.AlertDialog(heading="Delete this restore point?", body=f"It holds how your desktop was before {look.name if look else 'another look'}. "
                              "Without it, switching to a preset can't bring back everything that look has changed.")
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("del", "Delete")
        dlg.set_response_appearance("del", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.connect("response", lambda d, r: r == "del" and done())
        dlg.present(self)

    def _confirm_restore(self, b):
        dlg = Adw.AlertDialog(heading="Go back to this restore point?",
                              body="Everything returns to how it was at that moment, including panels, widgets, fonts and sounds. "
                                   "Your current state is saved as a new restore point first.")
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("ok", "Restore")
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.connect("response", lambda d, r: r == "ok" and self.do_apply(b, list(core.PARTS), restore_point=True, label_done="Restored"))
        dlg.present(self)

    def _backup_to_preset(self, b):
        n = core.duplicate(b, f"Restored {datetime.fromisoformat(b.data['created']):%b %d %H:%M}")
        self.render_preview(n)
        self.toast(f"Saved as preset “{n.name}”")

    # ------------------------------------------------------------------ schedule
    def fill_schedule(self):
        page = self.sched_page
        self._reset_page(page)
        s = core.load_schedule()
        presets = core.list_presets()
        ids = [p.data.get("builtin") or p.id for p in presets]
        names = [p.name for p in presets]
        g = Adw.PreferencesGroup(title="Automatic switching",
                                 description="Switch looks at set times. Scheduled switches change wallpapers, colours, terminal, prompt and fetch, "
                                             "never panels, fonts or sounds. They wait while a look from outside Rice Studio is in use.")
        en = Adw.SwitchRow(title="Switch automatically", active=s["enabled"])
        g.add(en)
        page.add(g)
        g2 = Adw.PreferencesGroup(title="Times")
        rows = []
        def add_row(slot):
            r = Adw.ActionRow(title="")
            hh, mm = [int(x) for x in slot["time"].split(":")]
            h = Gtk.SpinButton.new_with_range(0, 23, 1)
            h.set_value(hh)
            m = Gtk.SpinButton.new_with_range(0, 59, 5)
            m.set_value(mm)
            for sb in (h, m):
                sb.set_valign(Gtk.Align.CENTER)
                sb.set_width_chars(2)
                sb.set_wrap(True)
                sb.connect("output", lambda b: (b.set_text(f"{int(b.get_value()):02d}"), True)[1])
            tb = Gtk.Box(spacing=4)
            tb.append(h)
            tb.append(label(":", ("title-3",)))
            tb.append(m)
            r.add_prefix(tb)
            dd = Gtk.DropDown.new_from_strings(names)
            dd.set_valign(Gtk.Align.CENTER)
            dd.set_hexpand(True)
            if slot["preset"] in ids:
                dd.set_selected(ids.index(slot["preset"]))
            r.add_suffix(label("switch to", ("dim-label",)))
            r.add_suffix(dd)
            rm = icon_button("list-remove-symbolic", "Remove", lambda: (g2.remove(r), rows.remove(entry)))
            r.add_suffix(rm)
            entry = (h, m, dd)
            rows.append(entry)
            g2.add(r)
        for slot in s["slots"]:
            add_row(slot)
        addb = Gtk.Button(valign=Gtk.Align.CENTER)
        addb.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label="Add time"))
        addb.add_css_class("flat")
        addb.connect("clicked", lambda *_: add_row({"time": "12:00", "preset": ids[0] if ids else ""}))
        g2.set_header_suffix(addb)
        page.add(g2)
        g3 = Adw.PreferencesGroup()
        save = Gtk.Button(label="Save schedule", halign=Gtk.Align.END)
        save.add_css_class("suggested-action")
        save.add_css_class("pill")
        def on_save(*_):
            slots = [{"time": f"{int(h.get_value()):02d}:{int(m.get_value()):02d}", "preset": ids[dd.get_selected()]}
                     for h, m, dd in rows if ids]
            data = {"enabled": en.get_active(), "slots": sorted(slots, key=lambda x: x["time"])}
            try:
                if core.save_schedule(data, core.launcher_path()):
                    core.start_scheduled()
                self.toast("Schedule saved" + (" and turned on" if data["enabled"] else " (switched off)"))
            except Exception as e:
                self.toast(f"Could not save schedule: {e}")
        save.connect("clicked", on_save)
        g3.add(save)
        page.add(g3)
        page._groups = [g, g2, g3]


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_activate(self):
        win = self.props.active_window
        if not win and webapp.available():
            win = webapp.Window(self)
        elif not win:       # without WebKitGTK: the plain GTK window
            # Adwaita has every symbolic icon this app uses; some KDE/GTK themes do not
            Gtk.Settings.get_default().set_property("gtk-icon-theme-name", "Adwaita")
            prov = Gtk.CssProvider()
            prov.load_from_string(CSS)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            skin.apply()
            win = Window(self)
        win.present()


def main():
    app = App()
    rc = app.run([sys.argv[0]])
    if getattr(app, "restart", False):
        os.execv(sys.executable, [sys.executable, core.launcher_path()])
    return rc
