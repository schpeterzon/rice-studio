"""Cairo drawings: the multi-monitor desktop preview and the terminal preview."""
import getpass, json, math, os, socket
import cairo
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo

from . import core

_surf_cache = {}

def hex2rgb(h, a=1.0):
    h = (h or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)

def lum(h):
    r, g, b, _ = hex2rgb(h)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

def rrect(cr, x, y, w, h, r):
    r = max(0, min(r, w / 2, h / 2))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()

def _image(path):
    if not path:
        return None
    try:
        t = core.thumbnail(path)
    except Exception:
        return None
    if not t:
        return None
    if t not in _surf_cache:
        _surf_cache[t] = cairo.ImageSurface.create_from_png(t)
    return _surf_cache[t]

def paint_cover(cr, surf, x, y, w, h):
    sw, sh = surf.get_width(), surf.get_height()
    s = max(w / sw, h / sh)
    cr.save()
    cr.rectangle(x, y, w, h)
    cr.clip()
    cr.translate(x + (w - sw * s) / 2, y + (h - sh * s) / 2)
    cr.scale(s, s)
    cr.set_source_surface(surf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_GOOD)
    cr.paint()
    cr.restore()

def text(cr, s, x, y, size, color, bold=False, family="Inter, Cantarell, sans", align="left", maxw=None):
    lay = PangoCairo.create_layout(cr)
    fd = Pango.FontDescription.from_string(f"{family} {'Bold' if bold else ''} {max(1, size):.1f}px".replace("  ", " "))
    fd.set_absolute_size(max(1, size) * Pango.SCALE)
    lay.set_font_description(fd)
    lay.set_text(s, -1)
    if maxw:
        lay.set_width(int(maxw * Pango.SCALE))
        lay.set_ellipsize(Pango.EllipsizeMode.END)
    w, h = lay.get_pixel_size()
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    cr.set_source_rgba(*hex2rgb(color) if isinstance(color, str) else color)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lay)
    return w, h


# ---------------------------------------------------------------- desktop preview
def draw_desktop(cr, W, H, preset, screen_list=None, layout=None, dark_bg=True):
    """Draws every screen in its real arrangement with wallpaper, panels, widgets and two windows."""
    d = preset.data["desktop"]
    scr = screen_list or preset.data.get("screens") or core.screens()
    if layout is None:
        layout = preset.layout_summary(scr) if hasattr(preset, "layout_summary") else None
    sc = core.scheme_colors(d.get("colorscheme"))
    accent = d.get("accent") or sc["accent"]

    minx = min(s["x"] for s in scr); maxx = max(s["x"] + s["w"] for s in scr)
    miny = min(s["y"] for s in scr); maxy = max(s["y"] + s["h"] for s in scr)
    gap_px = 0.02 * (maxx - minx)
    span_w = (maxx - minx) + gap_px * (len(scr) - 1)
    stand = 0.10
    k = min((W * 0.94) / span_w, (H * (0.92 - stand)) / (maxy - miny))
    ox = (W - span_w * k) / 2
    oy = (H - (maxy - miny) * k * (1 + stand)) / 2

    order = sorted(scr, key=lambda s: s["x"])
    for n, s in enumerate(order):
        x = ox + (s["x"] - minx + gap_px * n) * k
        y = oy + (s["y"] - miny) * k
        w, h = s["w"] * k, s["h"] * k
        bez = max(2.5, w * 0.008)
        # stand
        cr.set_source_rgba(*(hex2rgb("#3a3d45") if dark_bg else hex2rgb("#b9bcc4")))
        cr.rectangle(x + w / 2 - w * 0.035, y + h + bez, w * 0.07, h * stand * 0.75)
        cr.fill()
        rrect(cr, x + w / 2 - w * 0.13, y + h + bez + h * stand * 0.72, w * 0.26, max(2, h * 0.025), 2)
        cr.fill()
        # bezel
        rrect(cr, x - bez, y - bez, w + 2 * bez, h + 2 * bez, bez * 1.6)
        cr.set_source_rgba(0.05, 0.05, 0.06, 1)
        cr.fill()
        cr.save()
        cr.rectangle(x, y, w, h)
        cr.clip()
        # wallpaper
        wall = d.get("wallpaper", {})
        choice = wall.get("screens", {}).get(str(s["i"])) or wall.get("all")
        surf = _image(core.resolve_wallpaper(choice, s, preset_dir=getattr(preset, "path", None)))
        if surf:
            paint_cover(cr, surf, x, y, w, h)
        else:
            cr.set_source_rgba(*hex2rgb(sc["view"]))
            cr.paint()
            msg = "No wallpaper"
            if choice and choice.startswith("live:"):
                try:
                    lc = json.loads(choice[5:])
                    msg = "Live ASCII · " + (lc.get("Scene") if lc.get("Mode") == "scene" else os.path.basename(os.path.dirname(lc.get("Anim") or "")) or os.path.basename(lc.get("Video") or "video"))
                except ValueError:
                    pass
            text(cr, msg, x + w / 2, y + h / 2 - 8, max(8, h * 0.05), sc["window_fg"], align="center")
        ks = k  # px per logical pixel
        # desktop widgets
        if layout:
            for desk in layout["desktops"]:
                if desk["screen"] != s["i"]:
                    continue
                for wd in desk["widgets"]:
                    if not wd.get("geo"):
                        continue
                    gx, gy, gw, gh = wd["geo"]
                    rx, ry, rw, rh = x + gx * ks, y + gy * ks, gw * ks, gh * ks
                    rrect(cr, rx, ry, rw, rh, max(2, 10 * ks))
                    cr.set_source_rgba(*hex2rgb(sc["window"], 0.72))
                    cr.fill_preserve()
                    cr.set_source_rgba(*hex2rgb(accent, 0.55))
                    cr.set_line_width(max(0.6, 1.5 * ks))
                    cr.stroke()
                    if rh > 10 and rw > 18:
                        text(cr, wd["name"], rx + rw / 2, ry + rh / 2 - min(rh * 0.18, 9) / 1.3,
                             min(rh * 0.18, max(5, 26 * ks)), sc["window_fg"], align="center", maxw=rw - 4)
        # windows: a terminal on the first 16:9 screen, a file manager on the first wide screen
        wide = s["w"] / s["h"] > 2
        if n == 0 or (wide and not any(o["w"] / o["h"] > 2 for o in order[:n])):
            _draw_window(cr, x, y, w, h, ks, preset, sc, accent, "terminal" if not wide else "files")
        # panels
        if layout:
            for p in layout["panels"]:
                if p["screen"] == s["i"]:
                    _draw_panel(cr, x, y, w, h, ks, p, sc, accent)
        elif n == 0:
            _draw_panel(cr, x, y, w, h, ks, {"location": "bottom", "thickness": 44, "floating": True,
                                             "widgets": [{"name": "App menu"}, {"name": "Taskbar"}, {"name": "System tray"}, {"name": "Clock"}]},
                        sc, accent)
        cr.restore()
        # label under the stand
        text(cr, f"{n + 1}", x + 8, y + 6, max(9, h * 0.045), (1, 1, 1, 0.75), bold=True)

def _draw_panel(cr, x, y, w, h, k, p, sc, accent):
    t = max(5, p["thickness"] * k)
    m = 8 * k if p.get("floating") else 0
    loc = p["location"]
    horiz = loc in ("top", "bottom")
    if horiz:
        px, pw, ph = x + m, w - 2 * m, t
        py = y + h - t - m if loc == "bottom" else y + m
        if p.get("fit"):   # a dock: only as wide as its content, centred
            u = t * 0.62
            need = sum(u * 1.35 * 7 if wd["name"].startswith("Taskbar") else u * 1.5 for wd in p["widgets"]) + t * 0.6
            pw = min(pw, need)
            px = x + (w - pw) / 2
    else:
        py, ph, pw = y + m, h - 2 * m, t
        px = x + w - t - m if loc == "right" else x + m
    rrect(cr, px, py, pw, ph, (8 * k + 2) if p.get("floating") else 0)
    cr.set_source_rgba(*hex2rgb(sc["window"], 0.9))
    cr.fill()
    ws = p["widgets"]
    unit = t * 0.62
    pos = (px if horiz else py) + t * 0.3
    end = (px + pw if horiz else py + ph) - t * 0.3
    # Split into left part (until the task manager), task icons, and a right-aligned tray + clock
    def icon(at, size, col, a=1.0, shape="sq"):
        cx = at if horiz else px + pw / 2 - size / 2
        cy = py + ph / 2 - size / 2 if horiz else at
        rrect(cr, cx, cy, size, size, size * (0.5 if shape == "dot" else 0.25))
        cr.set_source_rgba(*hex2rgb(col, a))
        cr.fill()
    right = []
    for wd in ws:
        nm = wd["name"]
        if nm in ("System tray", "Clock", "Show desktop") or right:
            right.append(nm)
            continue
        if nm.startswith("Taskbar"):
            for j in range(7):
                icon(pos, unit, sc["window_fg"], 0.55 if j else 0.9)
                if j == 0:
                    cx = pos + unit / 2 if horiz else px + pw / 2
                    cr.set_source_rgba(*hex2rgb(accent))
                    if horiz:
                        cr.rectangle(cx - unit * 0.3, py + ph - max(1, t * 0.09), unit * 0.6, max(1, t * 0.07))
                    cr.fill()
                pos += unit * 1.35
        elif nm == "Spacer":
            pos += unit * 0.7
        elif nm == "Global menu" and horiz:
            for word in ("File", "Edit", "View", "Help"):
                ww, _ = text(cr, word, pos, py + ph / 2 - unit * 0.36, unit * 0.62, sc["window_fg"], bold=word == "File")
                pos += ww + unit * 0.8
        elif nm in ("App menu", "App dashboard"):
            icon(pos, unit, accent, 1, "dot")
            pos += unit * 1.5
        else:
            icon(pos, unit * 0.8, sc["window_fg"], 0.4)
            pos += unit * 1.2
    for nm in reversed(right):
        if nm == "Clock":
            cw = unit * 2.6
            end -= cw
            if horiz:
                text(cr, "21:47", end + cw / 2, py + ph / 2 - unit * 0.33, unit * 0.62, sc["window_fg"], bold=True, align="center")
            end -= unit * 0.4
        elif nm == "System tray":
            for _ in range(4):
                end -= unit * 0.7
                icon(end, unit * 0.55, sc["window_fg"], 0.6, "dot")
                end -= unit * 0.3
        else:
            end -= unit * 0.9
            icon(end, unit * 0.6, sc["window_fg"], 0.35)

def _draw_window(cr, x, y, w, h, k, preset, sc, accent, kind):
    tcol = preset.data["terminal"]["colors"]
    if kind == "terminal":
        ww, wh = w * 0.42, h * 0.48
        wx, wy = x + w * 0.29, y + h * 0.2
        draw_terminal(cr, wx, wy, ww, wh, preset, scale=max(0.18, wh / 520), chrome=True)
    else:
        ww, wh = w * 0.36, h * 0.55
        wx, wy = x + w * 0.32, y + h * 0.16
        cr.save()
        rrect(cr, wx + 3, wy + 5, ww, wh, 8 * k * 2)
        cr.set_source_rgba(0, 0, 0, 0.25)
        cr.fill()
        rrect(cr, wx, wy, ww, wh, 8 * k * 2)
        cr.clip()
        cr.set_source_rgba(*hex2rgb(sc["view"]))
        cr.paint()
        bar = wh * 0.09
        cr.set_source_rgba(*hex2rgb(sc["header"]))
        cr.rectangle(wx, wy, ww, bar)
        cr.fill()
        cr.set_source_rgba(*hex2rgb(sc["window"]))
        cr.rectangle(wx, wy + bar, ww * 0.24, wh - bar)
        cr.fill()
        for j in range(6):
            cr.set_source_rgba(*hex2rgb(accent if j == 1 else sc["window_fg"], 0.9 if j == 1 else 0.25))
            rrect(cr, wx + ww * 0.03, wy + bar + wh * (0.05 + j * 0.09), ww * 0.17, wh * 0.045, 2)
            cr.fill()
        for r_ in range(3):
            for c_ in range(4):
                fx = wx + ww * (0.31 + c_ * 0.17)
                fy = wy + bar + wh * (0.07 + r_ * 0.28)
                rrect(cr, fx, fy, ww * 0.11, ww * 0.09, 3)
                cr.set_source_rgba(*hex2rgb(accent if (r_ + c_) % 3 == 0 else sc["window_fg"], 0.55 if (r_ + c_) % 3 == 0 else 0.18))
                cr.fill()
        cr.restore()


# ---------------------------------------------------------------- terminal preview
def _prompt_segments(preset):
    """Returns list of lines; each line is list of (text, colour, bold)."""
    t = preset.data["terminal"]["colors"]
    sh = preset.data["shell"]
    acc = t.get("accent", t["color4"])
    I = core.ICONS
    if sh.get("mode") == "raw":
        me = f"{getpass.getuser()}@{socket.gethostname().split('.')[0]}"
        line = [(me, t["color2"], True), (":", t["foreground"], False), ("~/dotfiles", t["color4"], True), ("$ ", t["foreground"], False)]
        return [line], [list(line)]
    style = sh.get("prompt", "informative")
    head = []
    if style == "two-line":
        head.append(("╭─", t["color8"], False))
    if sh.get("os_icon", True) and style != "minimal":
        head.append((I["os"] + " ", acc, False))
    if sh.get("show_user", True) and style in ("informative", "two-line"):
        head.append((getpass.getuser() + " ", t["color8"], False))
    head.append((I["folder"] + " ~/dotfiles ", t["color12"], True))
    head.append((I["branch"] + " main ", t["color2"], False))
    if style in ("informative", "two-line"):
        head.append((I["python"] + " 3.15 ", t["color3"], False))
    char = {"minimal": "› ", "lean": "❯ ", "informative": "❯ ", "two-line": "╰─❯ "}.get(style, "❯ ")
    if style in ("informative", "two-line"):
        return [head, [(char, acc, True)]], [head, [(char, acc, True)]]
    return [head + [(char, acc, True)]], [head + [(char, acc, True)]]

def _draw_tabs(cr, x, y, w, tb, pad, fs, font, t, acc, style):
    """kitty's tab bar in the chosen tab_bar_style (powerline round, slant, fade, separator)."""
    cr.set_source_rgba(*hex2rgb(t["background"]))
    cr.rectangle(x, y, w, tb)
    cr.fill()
    tabs = [("1: zsh", True), ("2: btop", False), ("3: nvim", False)]
    fsz = fs * 0.8
    tx = x + pad * 0.5
    ty, th = y + tb * 0.12, tb * 0.76
    for i, (label, active) in enumerate(tabs):
        tw = len(label) * fsz * 0.62 + fs * 1.6
        bg = acc if active else t["color0"]
        fg = t["background"] if active else t["color8"]
        if style == "powerline":            # round caps on both ends
            rrect(cr, tx, ty, tw, th, th / 2)
            cr.set_source_rgba(*hex2rgb(bg))
            cr.fill()
            gap = fs * 0.15
        elif style == "slant":              # parallelograms leaning right
            k = th * 0.45
            cr.move_to(tx + k, ty); cr.line_to(tx + tw + k, ty)
            cr.line_to(tx + tw, ty + th); cr.line_to(tx, ty + th); cr.close_path()
            cr.set_source_rgba(*hex2rgb(bg))
            cr.fill()
            gap = -k * 0.2
        elif style == "fade":               # flat tab whose edges fade into the bar
            g = cairo.LinearGradient(tx, 0, tx + tw, 0)
            r_, g_, b_, _ = hex2rgb(bg)
            for stop, a in ((0, 0), (0.18, 1), (0.82, 1), (1, 0)):
                g.add_color_stop_rgba(stop, r_, g_, b_, a)
            cr.rectangle(tx, ty, tw, th)
            cr.set_source(g)
            cr.fill()
            gap = 0
        else:                               # separator: flat blocks split by a thin bar
            cr.rectangle(tx, ty, tw, th)
            cr.set_source_rgba(*hex2rgb(bg if active else t["background"]))
            cr.fill()
            cr.set_source_rgba(*hex2rgb(t["color8"], 0.8))
            cr.rectangle(tx + tw + fs * 0.25, ty + th * 0.2, max(1, fs * 0.08), th * 0.6)
            cr.fill()
            gap = fs * 0.5
            if not active:
                fg = t["foreground"]
        text(cr, label, tx + tw / 2, ty + th * 0.12, fsz, fg, bold=active, family=font, align="center", maxw=tw)
        tx += tw + gap
        if tx > x + w - fs * 6:
            break

def draw_terminal(cr, x, y, w, h, preset, scale=1.0, chrome=True):
    T = preset.data["terminal"]
    t = T["colors"]
    font = T.get("font", "Fira Code") if T.get("mode") != "raw" else "Fira Code"
    op = T.get("opacity", 0.92) if T.get("mode") != "raw" else 0.95
    pad = T.get("padding", 14) * scale
    fs = 15 * scale * (T.get("size", 12.5) / 12.5)
    raw = T.get("mode") == "raw"
    # Corners as they will really look on this PC: rounded by the effect, by the title bar's
    # window theme (top corners), or square (kitty alone can't round its window)
    if raw:
        r = 8 * scale
    elif T.get("rounded", True) and core.corners_installed():
        r = T.get("radius", 12) * scale
    elif T.get("titlebar"):
        r = 8 * scale
    else:
        r = 1.5 * scale
    bar = T.get("titlebar") and not raw
    y0 = y
    cr.save()
    rrect(cr, x + 4 * scale, y + 7 * scale, w, h, r)
    cr.set_source_rgba(0, 0, 0, 0.35)
    cr.fill()
    rrect(cr, x, y, w, h, r)
    cr.clip()
    cr.set_source_rgba(*hex2rgb(t["background"], op))
    cr.paint()
    acc = t.get("accent", t["color4"])
    top = y
    if bar:  # window title bar drawn by KDE (close / maximize / minimize)
        hb = fs * 2.0
        cr.set_source_rgba(*hex2rgb(t["color0"]))
        cr.rectangle(x, y, w, hb)
        cr.fill()
        text(cr, "kitty", x + w / 2, y + hb * 0.24, fs * 0.85, t["foreground"], bold=True, align="center")
        cr.set_line_width(max(1, 1.4 * scale))
        bs = hb * 0.32
        for i, kind in enumerate(("close", "max", "min")):
            cx = x + w - hb * (0.6 + i * 0.95)
            cy = y + hb / 2
            if kind == "close":
                cr.arc(cx, cy, hb * 0.33, 0, 2 * math.pi)
                cr.set_source_rgba(*hex2rgb(t["color1"], 0.9))
                cr.fill()
                cr.set_source_rgba(*hex2rgb(t["background"]))
                cr.move_to(cx - bs / 2.4, cy - bs / 2.4); cr.line_to(cx + bs / 2.4, cy + bs / 2.4)
                cr.move_to(cx + bs / 2.4, cy - bs / 2.4); cr.line_to(cx - bs / 2.4, cy + bs / 2.4)
            elif kind == "max":
                cr.set_source_rgba(*hex2rgb(t["foreground"], 0.8))
                cr.rectangle(cx - bs / 2, cy - bs / 2, bs, bs)
            else:
                cr.set_source_rgba(*hex2rgb(t["foreground"], 0.8))
                cr.move_to(cx - bs / 2, cy + bs / 3); cr.line_to(cx + bs / 2, cy + bs / 3)
            cr.stroke()
        y += hb
        top = y
    style = T.get("tabs", "powerline") if T.get("mode") != "raw" else "powerline"
    if chrome and style != "hidden":
        tb = fs * 1.7
        top = y + tb
        _draw_tabs(cr, x, y, w, tb, pad, fs, font, t, acc, style)
    lh = fs * 1.45
    cy = top + pad * 0.8
    cx0 = x + pad

    def line(segs):
        nonlocal cy
        cx = cx0
        for s, col, b in segs:
            ww, _ = text(cr, s.replace(" ", "\u00a0"), cx, cy, fs, col, bold=b, family=font + ", Symbols Nerd Font Mono")
            cx += ww
        cy += lh
        return cx

    first, again = _prompt_segments(preset)
    for i, segs in enumerate(first):
        segs = list(segs)
        if i == len(first) - 1:
            segs = segs + [("eza --icons", t["foreground"], False)]
        line(segs)
    cols = [t["color4"], t["color4"], t["color2"], t["foreground"], t["color3"], t["color5"]]
    names = [" src", " wallpapers", " install.sh", " README.md", " palettes.json", " preview.png"]
    cx = cx0
    for j, (nm, col) in enumerate(zip(names, cols)):
        ww, _ = text(cr, (nm + "   ").replace(" ", "\u00a0"), cx, cy, fs, col, bold=j < 2, family=font + ", Symbols Nerd Font Mono")
        cx += ww
        if cx > x + w - pad - fs * 9 and j < len(names) - 1:
            cx = cx0
            cy += lh
    cy += lh
    # colour swatches row
    sw = min((w - 2 * pad) / 16, fs * 1.6)
    for i in range(16):
        cr.set_source_rgba(*hex2rgb(t[f"color{i}"]))
        rrect(cr, cx0 + (i % 8) * sw * 1.05 + (0 if i < 8 else 0), cy + (0 if i < 8 else sw * 0.62), sw * 0.95, sw * 0.55, 2)
        cr.fill()
    cy += sw * 1.35 + lh * 0.3
    for i, segs in enumerate(again):
        end = line(segs)
    # cursor
    cy -= lh
    cr.set_source_rgba(*hex2rgb(t.get("cursor", t["foreground"])))
    cr.rectangle(end + 1, cy + fs * 0.15, max(1.2, fs * 0.12), fs * 1.15)
    cr.fill()
    cr.restore()
    # border
    bw = 0 if raw else int(T.get("border", 0) or 0)
    if bw > 0:   # the border the preset really sets (kitty's or the Rounded Corners outline)
        bwp = max(1.0, bw * scale)
        rr = r
        rrect(cr, x + bwp / 2, y0 + bwp / 2, w - bwp, h - bwp, max(0, rr - bwp / 2))
        cr.set_source_rgba(*hex2rgb(T.get("border_color") or acc))
        cr.set_line_width(bwp)
        cr.stroke()


def render_preview_png(preset, path, W=1200, H=420):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.12, 0.13, 0.15)
    g.add_color_stop_rgb(1, 0.07, 0.075, 0.09)
    cr.set_source(g)
    cr.paint()
    draw_desktop(cr, W, H, preset)
    surf.write_to_png(str(path))
    return path
