"""Cairo drawings: the multi-monitor desktop preview, the terminal preview and the fetch thumbnails."""
import getpass, json, math, os, socket
import cairo
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo

from . import asciiart, core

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
def draw_desktop(cr, W, H, preset, screen_list=None, layout=None, dark_bg=True, fetch=None):
    """Draws every screen in its real arrangement with wallpaper, panels, widgets and two windows. fetch: what
    fetch.preview() returned for this preset."""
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
            _draw_window(cr, x, y, w, h, ks, preset, sc, accent, "terminal" if not wide else "files", fetch)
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

def _draw_window(cr, x, y, w, h, k, preset, sc, accent, kind, fetch=None):
    tcol = preset.data["terminal"]["colors"]
    if kind == "terminal":
        ww, wh = w * 0.42, h * 0.48
        wx, wy = x + w * 0.29, y + h * 0.2
        draw_terminal(cr, wx, wy, ww, wh, preset, scale=max(0.18, wh / 520), chrome=True, fetch=fetch)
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

# frames are drawn as lines from the middle of the cell, so that they join up as they do in kitty
BOX = {"│": "ud", "─": "lr", "╭": "dr", "╮": "dl", "╰": "ur", "╯": "ul", "├": "udr", "└": "ur", "┌": "dr", "┐": "dl", "┘": "ul"}
DOTS = [(0, 0, 0x01), (0, 1, 0x02), (0, 2, 0x04), (1, 0, 0x08), (1, 1, 0x10), (1, 2, 0x20), (0, 3, 0x40), (1, 3, 0x80)]

def _cells(cr, family, fs):
    """A text layout with exact (not rounded) positions, and the width and height of a kitty cell."""
    lay = PangoCairo.create_layout(cr)
    ctx = lay.get_context()
    opts = cairo.FontOptions()
    opts.set_hint_metrics(cairo.HINT_METRICS_OFF)
    PangoCairo.context_set_font_options(ctx, opts)
    ctx.set_round_glyph_positions(False)
    fd = Pango.FontDescription()
    fd.set_family(family)
    fd.set_absolute_size(max(1, fs) * Pango.SCALE)
    lay.set_font_description(fd)
    lay.set_text("0" * 20, -1)
    w, h = lay.get_size()
    return lay, w / Pango.SCALE / 20, h / Pango.SCALE * 1.12   # kitty.conf: modify_font cell_height 112%

def draw_grid(cr, grid, x, y, cw, ch, fg=(200, 204, 212), family="monospace", fs=None):
    """A grid of [character, colour, background] cells (see asciiart). Blocks, braille and frames are drawn as
    shapes, everything else as text."""
    fs = fs or cw / 0.6
    def paint(c):
        cr.set_source_rgb(c[0] / 255, c[1] / 255, c[2] / 255)
    cr.save()
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    for r, row in enumerate(grid):
        for n in (0, 1):                # upper and lower half of the line
            top, end = y + (r + n / 2) * ch, y + (r + n / 2 + 0.5) * ch
            start = last = None
            for c in range(len(row) + 1):
                col = None
                if c < len(row):
                    s, f, b = row[c]
                    col = (f or fg) if s == "█" or s == "▀▄"[n] else b
                if col != last:
                    if last:
                        paint(last)
                        cr.rectangle(x + start * cw, top, (c - start) * cw, end - top)
                        cr.fill()
                    start, last = c, col
    cr.set_antialias(cairo.ANTIALIAS_DEFAULT)
    lay = _cells(cr, family, fs)[0]
    cr.set_line_width(max(1, fs * 0.07))
    for r, row in enumerate(grid):
        c, top = 0, y + r * ch
        while c < len(row):
            s, f = row[c][0], row[c][1] or fg
            left = x + c * cw
            if s in " █▀▄":
                c += 1
                continue
            paint(f)
            if s in BOX:
                mx, my, d = left + cw / 2, top + ch / 2, BOX[s]
                ends = {"u": (mx, top), "d": (mx, top + ch), "l": (left, my), "r": (left + cw, my)}
                if s in "╭╮╰╯":
                    v, h = ends[d[0]], ends[d[1]]
                    cr.move_to(*v)
                    cr.line_to(mx, my + (cw / 2 if d[0] == "d" else -cw / 2))
                    cr.curve_to(mx, my, mx, my, *h)
                else:
                    for e in d:
                        cr.move_to(mx, my)
                        cr.line_to(*ends[e])
                cr.stroke()
                c += 1
            elif 0x2800 <= ord(s) <= 0x28ff:
                for dx, dy, bit in DOTS:
                    if ord(s) - 0x2800 & bit:
                        cr.new_sub_path()
                        cr.arc(left + cw * (0.27 + 0.46 * dx), top + ch * (0.125 + 0.25 * dy), cw * 0.17, 0, 2 * math.pi)
                cr.fill()
                c += 1
            else:                       # text of one colour; icons alone, they can be wider than a cell
                e = c + 1
                while ord(s) < 0xe000 and e < len(row) and row[e][0] not in BOX and row[e][0] not in "█▀▄" \
                        and ord(row[e][0]) < 0x2800 and (row[e][0] == " " or (row[e][1] or fg) == f):
                    e += 1
                lay.set_text("".join(q[0] for q in row[c:e]).rstrip(" ").replace(" ", "\u00a0"), -1)
                cr.move_to(left, top + (ch - lay.get_size()[1] / Pango.SCALE) / 2)
                PangoCairo.show_layout(cr, lay)
                c = e
    cr.restore()

def _palette_basic(t):
    """The 16 colours of a palette, by the number an escape code has for them."""
    rgb = lambda h: tuple(round(v * 255) for v in hex2rgb(h)[:3])
    return {(30 if i < 8 else 82) + i: rgb(t[f"color{i}"]) for i in range(16)}

def draw_terminal(cr, x, y, w, h, preset, scale=1.0, chrome=True, fetch=None):
    """fetch: what fetch.preview() returns. It is shown instead of a sample command, smaller when that is needed
    to make it fit."""
    T = preset.data["terminal"]
    t = T["colors"]
    font = T.get("font", "Fira Code") if T.get("mode") != "raw" else "Fira Code"
    op = T.get("opacity", 0.92) if T.get("mode") != "raw" else 0.95
    raw = T.get("mode") == "raw"
    first, again = _prompt_segments(preset)
    fs = 15 * (T.get("size", 12.5) / 12.5)
    pad = T.get("padding", 14)
    if fetch:
        info = asciiart.parse_ansi("\n".join(fetch["info"]), _palette_basic(t))
        logo, (above, left, right) = fetch["logo"] or [], fetch["pad"] if fetch["logo"] else (0, 0, 0)
        beside = left + len(logo[0]) + right if logo else 0
        lines = max(len(info), above + len(logo))
        cols = beside + max(len("".join(c[0] for c in row).rstrip()) for row in info)
        _, cw, ch = _cells(cr, font + ", Symbols Nerd Font Mono", fs)
        bars = (2.0 if T.get("titlebar") and not raw else 0) + (1.7 if chrome and T.get("tabs", "powerline") != "hidden" else 0)
        scale = min(scale, w / (2 * pad + cols * cw), h / (bars * fs + 1.5 * pad + (lines + len(again)) * ch))
    pad, fs = pad * scale, fs * scale
    # Corners as they will really look on this PC: rounded by the effect, by the title bar's
    # window theme (top corners), or square (kitty alone can't round its window)
    if raw:
        r = 8 * scale
    elif T.get("rounded", True) and core.corners_ready():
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
        _draw_tabs(cr, x, y, w, tb, pad if bar else max(pad, r), fs, font, t, acc, style)    # clear of the corners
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

    if fetch:
        cw, lh = cw * scale, ch * scale
        fg = tuple(round(v * 255) for v in hex2rgb(t["foreground"])[:3])
        for grid, col, down in ((logo, left, above), (info, beside, 0)):
            draw_grid(cr, grid, cx0 + col * cw, cy + down * lh, cw, lh, fg, font + ", Symbols Nerd Font Mono", fs)
        cy += lines * lh
    else:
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


# ---------------------------------------------------------------- thumbnails of looks, logos and fonts
def draw_logo(cr, x, y, w, h, grid):
    """A logo as large as it fits, in whole pixels when it is at least twice its own size: that keeps pixel art sharp."""
    px = min(w / len(grid[0]), h / (2 * len(grid)))
    px = int(px) if px >= 2 else px
    draw_grid(cr, grid, x + round((w - px * len(grid[0])) / 2), y + round((h - 2 * px * len(grid)) / 2), px, 2 * px)

def draw_fetch_card(cr, w, h, grid, back, fg="#c8ccd4", labels=(), wall=None, opacity=1.0, radius=9):
    """One thumbnail: a logo, or a whole theme (logo and info lines, which are bars in the colours of `labels`).
    With a wallpaper it is a terminal window on top of that."""
    cr.save()
    rrect(cr, 0, 0, w, h, radius)
    cr.clip()
    x, y, W, H = 0, 0, w, h
    surf = _image(wall) if wall else None
    if surf:
        paint_cover(cr, surf, 0, 0, w, h)
        x, y = round(w * 0.09), round(h * 0.13)
        W, H = w - 2 * x, h - 2 * y
        rrect(cr, x, y, W, H, radius / 2)
        cr.set_source_rgba(*hex2rgb(back, max(0.5, opacity)))
        cr.fill()
    else:
        cr.set_source_rgba(*hex2rgb(back))
        cr.paint()
    m = H * 0.12
    if not labels:
        if grid:
            draw_logo(cr, x + m, y + m, W - 2 * m, H - 2 * m, grid)
        cr.restore()
        return
    if grid:
        draw_logo(cr, x + m, y + m, W * 0.52 - m, H - 2 * m, grid)
    n = min(8, max(6, len(labels)))
    step = (H - 2 * m) / n
    bx, bw = x + W * 0.58, W * 0.42 - m
    for i in range(n):
        by, bh = y + m + (i + 0.25) * step, max(1.5, step * 0.42)
        rrect(cr, bx, by, bw * 0.3, bh, bh / 2)
        cr.set_source_rgba(*hex2rgb(labels[i * len(labels) // n]))
        cr.fill()
        rrect(cr, bx + bw * 0.38, by, bw * (0.62, 0.45, 0.55, 0.36, 0.5, 0.6, 0.4, 0.52)[i], bh, bh / 2)
        cr.set_source_rgba(*hex2rgb(fg, 0.55))
        cr.fill()
    cr.restore()


def render_preview_png(preset, path, W=1200, H=420):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.12, 0.13, 0.15)
    g.add_color_stop_rgb(1, 0.07, 0.075, 0.09)
    cr.set_source(g)
    cr.paint()
    from . import fetch
    try:
        own = fetch.preview_of(preset)
    except Exception:       # a picture that is gone, for example: the terminal shows a sample command instead
        own = None
    draw_desktop(cr, W, H, preset, fetch=own)
    surf.write_to_png(str(path))
    return path
