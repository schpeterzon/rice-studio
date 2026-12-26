"""The drawn parts of the README: the animated title, the moons in front of the headings, the palette cards and the footer.
Everything is plain SVG on one dot grid, in the Dot Orbit style: no scripts, no fonts, no bitmaps.

    python generators/readme_art.py docs/art          # needs numpy, scipy, fonttools and a Fira Code font file
"""
import math, os, subprocess, sys
import numpy as np
from scipy.ndimage import map_coordinates

COLS, ROWS, PX = 141, 64, 6                      # the grid: 141 × 64 dots, 6 px apart = 846 px, the width of a README
T, SEG = 22.0, 4.4                               # one loop, one look
STEPS = ["night", "day", "moss", "slate", "restore"]
THEMES = {
    "dark": dict(fg="#f0f3f8", dim="#8b949e", grid="#343c49", bloom="#2a3f78",
                 ring=["#7f9cf5", "#55b4ea", "#a4d07c", "#f2c063", "#ff6b4a"], wave=["#5fd4c4", "#f0b354", "#e0c07a", "#86b0ea", "#6f8cff"]),
    "light": dict(fg="#1f2630", dim="#59636e", grid="#c6ced8", bloom="#ffffff",
                  ring=["#4a68e0", "#2788c4", "#5a9336", "#c98a12", "#f0532f"], wave=["#1a9c8c", "#d08a1c", "#b48a34", "#3f7cc4", "#4a6cf0"]),
}

GRID = [.035, .055, .075, .095, .115]
# ---------------------------------------------------------------- the letters, two dots thick
LETTERS = {
"R": "#########. ########## ##......## ##......## ##......## ##......## ########## #########. ##...###.. ##....###. ##.....##. ##.....### ##......## ##......##",
"I": " ".join(["##"] * 14),
"C": ".########. ########## ##......## ##........ ##........ ##........ ##........ ##........ ##........ ##........ ##........ ##......## ########## .########.",
"E": "######### ######### ##....... ##....... ##....... ##....... ########. ########. ##....... ##....... ##....... ##....... ######### #########",
"S": ".########. ########## ##......## ##........ ##........ ##........ #########. .######### ........## ........## ........## ##......## ########## .########.",
"T": "########## ########## " + " ".join(["....##...."] * 12),
"U": " ".join(["##......##"] * 12) + " ########## .########.",
"D": "########.. #########. ##.....### " + " ".join(["##......##"] * 8) + " ##.....### #########. ########..",
"O": ".########. ########## " + " ".join(["##......##"] * 10) + " ########## .########.",
}

def word(text, x, y, gap=3):
    cells = []
    for ch in text:
        rows = LETTERS[ch].split()
        cells += [(x + i, y + j) for j, r in enumerate(rows) for i, c in enumerate(r) if c == "#"]
        x += len(rows[0]) + gap
    return cells

# ---------------------------------------------------------------- dots as short paths
def dots(cells):
    """grid cells -> path data. Drawn with round caps and the dash pattern "0 1", every whole step of a line is one dot."""
    rows = {}
    for i, j in cells: rows.setdefault(j, set()).add(i)
    out = []
    for j in sorted(rows):
        xs = sorted(rows[j]); a = xs[0]
        for p, q in zip(xs, xs[1:] + [None]):
            if q != p + 1: out.append(f"M{a} {j}h{p - a or ''}.1"); a = q
    return "".join(out)

_noise = np.random.default_rng(4).random((64, 64))
def surface(lon, lat, period):
    """a rocky surface that repeats every `period` radians, so a third of a turn loops without a seam"""
    s = n = 0; a = 1
    for o in range(4):
        m = 6 * 2 ** o
        s = s + a * map_coordinates(_noise[:, :m], [np.mod(lat * 3.2 * 2 ** o + 11 * o, 64), np.mod(lon / period * m, m)], order=1, mode="grid-wrap")
        n += a; a *= .55
    return s / n

PERIOD = math.tau / 3
def planet(cx, cy, R, turn, ink):
    j, i = np.mgrid[math.floor(cy - R):math.ceil(cy + R) + 1, math.floor(cx - R):math.ceil(cx + R) + 1]
    x, y = (i - cx) / R, (j - cy) / R; keep = x * x + y * y < 1; i, j, x, y = i[keep], j[keep], x[keep], y[keep]
    z = np.sqrt(1 - x * x - y * y); L = np.array([-.62, -.58, .42]); L /= np.linalg.norm(L); lam = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
    t = math.radians(-14); xr, yr = x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)
    tex = surface(np.arctan2(xr, z) + turn * PERIOD, np.arcsin(np.clip(yr, -1, 1)), PERIOD)
    band = .5 + .5 * np.sin((yr * 5.2 + 1.5 * (tex - .5)) * math.pi)
    albedo = .50 + .50 * np.clip((tex - .32) / .36, 0, 1) + .20 * band
    v = np.clip(lam * albedo * 1.2, 0, 1)
    if ink: v = np.clip(1 - np.clip(lam, 0, 1) ** .8 * (.40 + .66 * albedo), .04, 1)      # on paper the shadow carries the dots
    return i, j, v

def ring(cx, cy, R, A, B, deg):
    """the orbit, snapped to the grid: (cell, angle, nearness), without the part behind the planet"""
    ca, sa = math.cos(math.radians(deg)), math.sin(math.radians(deg)); seen = set(); out = []
    for k in range(6000):
        t = math.tau * k / 6000; ex, ey = A * math.cos(t), B * math.sin(t); x, y = cx + ex * ca + ey * sa, cy - ex * sa + ey * ca
        if ey < 0 and math.hypot(x - cx, y - cy) < R + .3: continue
        p = (round(x), round(y))
        if p not in seen: seen.add(p); out.append((p, t / math.tau, .5 + .5 * math.sin(t)))
    return out

def mix(a, b, t):
    return "#" + "".join(f"{round(int(a[k:k+2], 16) * (1 - t) + int(b[k:k+2], 16) * t):02x}" for k in (1, 3, 5))

# ---------------------------------------------------------------- outlined text (an <img> SVG can't load fonts)
def font_file(pattern="Fira Code:style=Regular"):
    f = os.environ.get("README_FONT") or subprocess.run(["fc-match", "-f", "%{file}", pattern], capture_output=True, text=True).stdout
    if "Fira" not in f: sys.exit("Fira Code not found: install it or set README_FONT=/path/to/FiraCode.ttf")
    return f

class Outline:
    def __init__(self, size, wght=400, font=None):
        from fontTools.ttLib import TTFont
        from fontTools.varLib.instancer import instantiateVariableFont
        f = TTFont(font or font_file())
        if "fvar" in f: f = instantiateVariableFont(f, {"wght": wght})
        self.f, self.s = f, size / f["head"].unitsPerEm; self.cmap, self.gs = f.getBestCmap(), f.getGlyphSet(); self.adv = self.gs["a"].width * self.s
    def glyph(self, ch, x=0, y=0, nd=2):
        if ch == "❯":                                            # not in Fira Code
            e = self.s * self.f["head"].unitsPerEm; pts = [(.13, .63), (.25, .63), (.47, .335), (.25, .04), (.13, .04), (.34, .335)]
            return "M" + "L".join(f"{x + a * e:.{nd}f} {y - b * e:.{nd}f}" for a, b in pts) + "Z"
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen
        pen = SVGPathPen(self.gs, ntos=lambda v: f"{v:.{nd}f}".rstrip("0").rstrip(".") if "." in f"{v:.{nd}f}" else f"{v:.{nd}f}")
        self.gs[self.cmap[ord(ch)]].draw(TransformPen(pen, (self.s, 0, 0, -self.s, x, y))); return pen.getCommands()
    def text(self, t, x, y, nd=2):
        return "".join(self.glyph(ch, x + k * self.adv, y, nd) for k, ch in enumerate(t) if ch != " ")

# ---------------------------------------------------------------- the title
# A browser repaints the picture only when something in it changes, so everything moves on a shared clock:
# ten steps a second for the planet, the waves and the orbit, thirty for the short ripples.
TICK, FINE = 1 / 10, 1 / 30

def num(v, n=4): return f"{v:.{n}f}".rstrip("0").rstrip(".") if v else "0"

WAVES = [(58.2, 1.9, 36, 2.2, 1.2, 2), (55.4, 2.5, 47, .4, 1.65, 1)]       # height, swing, length, start, thickness, ticks per dot
def wave(k, y, amp, per, ph, w, step, col, more="", top=48, rows=ROWS):
    """one long pattern, moved by whole dots"""
    lv = {}
    for i in range(COLS + per):
        a = math.tau * i / per + ph; yc = y + amp * math.sin(a); lit = .30 + .70 * (.5 + .5 * math.sin(a + 1))
        for j in range(top, rows):
            I = math.exp(-((j - yc) / w) ** 2) * lit
            if I > .1: lv.setdefault(min(5, int(I * 6)), []).append((i, j))
    return (f'<g class="w{k}">' + "".join(f'<path stroke-width="{.24 + .66 * (q + .5) / 6:.2f}" opacity="{min(1, .22 + .85 * (q + .5) / 6):.2f}" d="{dots(cs)}"/>' for q, cs in sorted(lv.items())) + "</g>",
            f".w{k}{{stroke:{col};animation:w{k} {num(per * step * TICK)}s steps({per}) infinite{more}}}@keyframes w{k}{{to{{transform:translateX(-{per}px)}}}}")

def hero(theme):
    c = THEMES[theme]; ink = theme == "light"
    pct = lambda t: num(t / T * 100) + "%"
    CX, CY, R = 104, 25, 22                                        # the planet
    ox, oy = 45, 45                                                # where Enter is pressed: the ripples start here
    enter = [k * SEG + 44 * FINE for k in range(5)]
    wait = lambda i, j: round(math.hypot(i - ox, j - oy) / 2)      # how many fine steps until a ripple reaches a dot
    late = lambda n: num(n * FINE - T, 3) + "s"                    # negative, so everything is already running when the page opens
    css, defs = [], {}

    # ---- planet: 60 drawn frames, a third of a turn
    N, LV, frames = 60, 9, []
    for n in range(N):
        i, j, v = planet(CX, CY, R, n / N, ink); lv = np.clip((v ** .85 * LV).astype(int), 0, LV - 1)
        frames.append(f'<g class="f" style="--n:{n}">' + "".join(f'<path class="l{k}" d="{dots(zip(i[lv == k].tolist(), j[lv == k].tolist()))}"/>' for k in range(LV) if (lv == k).any()) + "</g>")
    for k in range(LV):
        v = (k + .5) / LV; css.append(f".l{k}{{stroke-width:{.2 + .72 * v:.2f};stroke:{mix(c['grid'], c['fg'], min(1, .16 + 1.02 * v ** .8))}}}")
    css += [f".f{{visibility:hidden;animation:f {N * TICK:g}s step-end calc(var(--n)*{TICK}s - {N * TICK:g}s) infinite}}.f:first-child{{visibility:visible}}",
            f"@keyframes f{{0%{{visibility:visible}}{num(100 / N)}%,to{{visibility:hidden}}}}"]

    # ---- a colour that changes with every command
    def hue(name, cols, prop="stroke"):
        return f"@keyframes {name}{{0%,to{{{prop}:{cols[4]}}}" + "".join(f"{pct(e)}{{{prop}:{cols[k - 1]};animation-timing-function:steps(6)}}{pct(e + 6 * FINE)}{{{prop}:{cols[k]}}}" for k, e in enumerate(enter)) + "}"

    # ---- the orbit, with a bright dot running along it
    lap = 60; cells = ring(CX, CY, R, 35, 8.6, -14); orbit = ""; tail = [.55, .42, .34, .27, .21, .16, .11, .07, .03, 0]
    for k, (p, t, near) in enumerate(cells):
        tick = int(t * lap); head = k + 1 == len(cells) or int(cells[k + 1][1] * lap) != tick
        orbit += f'<path style="--w:{.40 + .28 * near:.2f}px;--h:{".95" if head else ".6"}px;--r:{num((tick - lap) * TICK, 1)}s;--d:{late(wait(*p))}" opacity="{.45 + .55 * near:.2f}" d="M{p[0]} {p[1]}h.1"/>'
    css += [f".o path{{stroke:{c['ring'][0]};stroke-width:var(--w);animation:h {T:g}s step-end var(--d) infinite,r {lap * TICK:g}s step-end var(--r) infinite}}", hue("h", c["ring"]),
            "@keyframes r{0%{stroke-width:calc(var(--w) + var(--h))}" + "".join(f"{num((k + 1) / lap * 100, 2)}%{{stroke-width:calc(var(--w) + {w}px)}}" for k, w in enumerate(tail)) + "}"]

    # ---- two waves
    waves = ""
    for k, w in enumerate(WAVES):
        g, r = wave(k, *w, c["fg"] if k else c["wave"][0], "" if k else f",v {T:g}s step-end {late(24)} infinite"); waves += g; css.append(r)
    css.append(hue("v", c["wave"]))

    # ---- the name, split by distance so the ripple runs through it
    letters = {}
    for p in word("RICE", 0, 7) + word("STUDIO", 0, 25): letters.setdefault(wait(*p), []).append(p)
    name = "".join(f'<path style="--d:{late(g)}" d="{dots(cs)}"/>' for g, cs in sorted(letters.items()))
    css += [f".n{{stroke-width:.86}}.n path{{stroke:{c['fg']};animation:n {T:g}s step-end var(--d) infinite}}",
            f"@keyframes n{{0%,to{{stroke:{c['fg']}}}" + "".join(f"{pct(e)}{{stroke:{c['fg']};animation-timing-function:step-start}}{pct(e + 2 * FINE)}{{stroke:{c['ring'][k]};animation-timing-function:steps(7)}}{pct(e + 23 * FINE)}{{stroke:{c['fg']}}}" for k, e in enumerate(enter)) + "}"]

    # ---- the ripple over the empty grid
    taken = {p for g in letters.values() for p in g}; free = {}
    edge = lambda i, j: min(1, min(i + 1, COLS - i) / 14) * min(1, min(j + 1, ROWS - j) / 9)
    for j in range(ROWS):
        for i in range(COLS):
            if (i, j) not in taken and math.hypot(i - CX, j - CY) >= R and edge(i, j) >= .3: free.setdefault((wait(i, j), min(2, int(edge(i, j) * 3))), []).append((i, j))
    ripple = "".join(f'<path style="--d:{late(g)};--s:{max(.34, .74 - g * .008) * (.5, .75, 1)[q]:.2f}" d="{dots(cs)}"/>' for (g, q), cs in sorted(free.items()))
    css += [f".q path{{visibility:hidden;animation:q {T:g}s step-end var(--d) infinite}}", "@keyframes q{0%,to{visibility:hidden}" +
            "".join(f"{pct(e)}{{visibility:visible;stroke:{c['ring'][k]};stroke-width:.4;opacity:.8}}" + "".join(f"{pct(e + n * FINE)}{{visibility:visible;stroke:{c['ring'][k]};stroke-width:{w};opacity:{o}}}" for n, w, o in
                    ((1, "var(--s)", 1), (3, ".46", .9), (4, ".36", .75), (6, ".3", .6), (8, ".26", .45), (10, ".22", .3), (12, ".2", .15))) + f"{pct(e + 14 * FINE)}{{visibility:hidden}}" for k, e in enumerate(enter)) + "}"]

    # ---- a few stars
    rng = np.random.default_rng(11); stars = ""
    while stars.count("<path") < 15:
        i, j = int(rng.integers(3, COLS - 3)), int(rng.integers(1, 47)); d, w = rng.integers(0, 70), rng.choice([.4, .5, .62])
        if math.hypot(i - CX, j - CY) < R + 5 or any((i + a, j + b) in taken for a in range(-3, 4) for b in range(-3, 4)) or (j > 40 and i < 60): continue
        stars += f'<path style="--d:-{d * TICK:.1f}s" stroke-width="{w}" d="M{i} {j}h.1"/>'
    glow = [.12, .2, .35, .55, .75, .85, .75, .55, .35, .2]
    css.append(f".s path{{stroke:{c['fg']};opacity:.5;animation:s 7s step-end var(--d) infinite}}@keyframes s{{" + "".join(f"{k * 10}%{{opacity:{o}}}" for k, o in enumerate(glow)) + "}")

    # ---- the command line
    ol = Outline(15.4 / PX); adv = ol.adv; x0, y0 = .1, 46.2; keys, moves = [], []
    def put(ch, col):
        defs.setdefault(ch, ol.glyph(ch, nd=3)); return f'<use href="#g{ord(ch)}" x="{x0 + col * adv:.3f}" y="{y0}"'
    def typed(text, col, start, end, cls, still):
        """types `text` at `start`, letter by letter, and takes it back so that the last one is gone at `end`"""
        out = ""
        for k, ch in enumerate(text):
            a, b = start + k * 2 * FINE, end - k * FINE; moves.append((a, col + k + 1)); moves.append((b, col + k))
            if ch == " ": continue
            out += put(ch, col + k) + f' class="k {cls}{" on" if still else ""}" style="animation-name:t{len(keys)}"/>'
            keys.append(f"@keyframes t{len(keys)}{{0%,to{{visibility:hidden}}{pct(a)}{{visibility:visible}}{pct(b)}{{visibility:hidden}}}}")
        return out
    line = put("❯", 0) + ' class="p"/>' + "".join(put(ch, 2 + k) + "/>" for k, ch in enumerate("rice-studio"))
    line += typed("apply ", 14, 5 * FINE, 4 * SEG, "", True)
    for k, w in enumerate(STEPS[:4]): line += typed(w, 20, k * SEG + (18 if k == 0 else 12) * FINE, (k + 1) * SEG - 7 * FINE, f"a{k}", k == 0)
    line += typed("restore", 14, 4 * SEG + 12 * FINE, T - 2 * FINE, "a4", False)
    line += f'<g class="u"><rect x="{x0 + .12:.2f}" y="{y0 - 2.15:.2f}" width=".32" height="2.8"/></g>'
    css += keys + [f".k{{visibility:hidden;animation:{T:g}s step-end infinite}}.on{{visibility:visible}}.c{{fill:{c['fg']}}}.p{{fill:{c['ring'][0]};animation:p {T:g}s step-end infinite}}", hue("p", c["ring"], "fill"),
            "".join(f".a{k}{{fill:{col}}}" for k, col in enumerate(c["ring"])),
            f".u{{transform:translateX({25 * adv:.3f}px);animation:u {T:g}s step-end infinite}}.u rect{{animation:b 1s step-end infinite}}@keyframes b{{50%{{opacity:0}}}}",
            f"@keyframes u{{0%,to{{transform:translateX({14 * adv:.3f}px)}}" + "".join(f"{pct(t)}{{transform:translateX({col * adv:.3f}px)}}" for t, col in sorted(moves)) + "}",
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"]

    # ---- put together. Fades are done with dot sizes: a mask over the whole picture costs more than everything else in it
    box = lambda k: f"M{k * 3} {k * 2}h{COLS - k * 6}v{ROWS - k * 4}h{k * 6 - COLS}z"
    lib = "".join(f'<path id="g{ord(ch)}" d="{d}"/>' for ch, d in defs.items())
    lib += "".join(f'<pattern id="d{k}" width="1" height="1" patternUnits="userSpaceOnUse"><circle cx=".5" cy=".5" r="{r}" fill="{c["grid"]}"/></pattern>' for k, r in enumerate(GRID))
    lib += ('<linearGradient id="x"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".12" stop-color="#fff"/><stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<mask id="e" style="mask-type:alpha" maskUnits="userSpaceOnUse" x="0" y="50" width="{COLS}" height="14"><path fill="url(#x)" d="M0 50h{COLS}v14H0z"/></mask>')
    body = "".join(f'<path fill="url(#d{k})" fill-rule="evenodd" d="{box(k)}{box(k + 1) if k < len(GRID) - 1 else ""}"/>' for k in range(len(GRID)))
    if not ink:
        lib += '<radialGradient id="b">' + "".join(f'<stop offset="{o}" stop-color="{c["bloom"]}" stop-opacity="{a}"/>' for o, a in ((0, .55), (.45, .24), (.75, .07), (1, 0))) + "</radialGradient>"
        body = f'<ellipse cx="{CX + 2}" cy="{CY + 5}" rx="35" ry="30" fill="url(#b)"/>' + body
    grid = '<g fill="none" stroke-linecap="round" stroke-dasharray="0 1" transform="translate(.5 .5)">'
    body += f'{grid}<g class="s">{stars}</g><g class="q">{ripple}</g><g>{"".join(frames)}</g><g class="o">{orbit}</g><g class="n">{name}</g></g><g mask="url(#e)">{grid}{waves}</g></g><g class="c">{line}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {COLS} {ROWS}" width="{COLS * PX}" height="{ROWS * PX}" role="img" aria-label="Rice Studio">'
            f'<style>{"".join(css)}</style><defs>{lib}</defs>{body}</svg>')

# ---------------------------------------------------------------- the small ones
HOT, GREY = "#f0633c", "#737c88"                                 # both can be read on white and on GitHub's dark grey, so one file is enough
def svg(w, h, body, label="", box=None): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box or f"0 0 {w} {h}"}" width="{w}" height="{h}" role="img" aria-label="{label}">{body}</svg>'

def moon(k, n, R=5, w=30, h=30):
    """the moon in front of a heading: it waxes from section to section"""
    th = math.radians(142 * (1 - k / (n - 1))); lv = {}
    for j in range(-R, R + 1):
        for i in range(-R, R + 1):
            x, y = i / (R + .35), j / (R + .35); r2 = x * x + y * y
            if r2 < 1: lam = max(0, x * math.sin(th) + math.sqrt(1 - r2) * math.cos(th)); lv.setdefault(round(min(1, lam * 1.5) ** .7 * 5), []).append((i, j))
    m = R + .75; u = 2 * m / 25                                # 25 px of moon; the space below lifts it to the middle of the capitals
    return svg(w, h, '<g fill="none" stroke-linecap="round" stroke-dasharray="0 1">' + "".join(f'<path stroke="{HOT if q else GREY}" stroke-width="{.34 + .58 * q / 5:.2f}" opacity="{.55 if q == 0 else .8 + .04 * q:.2f}" d="{dots(cs)}"/>' for q, cs in sorted(lv.items())) + "</g>", box=f"{-m:.2f} {-m:.2f} {w * u:.3f} {h * u:.3f}")

def palettes(css_w=846, per_row=6, gap=12, label=25, CW=36, CH=25, R=6.2):
    """every built-in palette, wearing the same little planet. Your own fills what is left of the last row."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "studio")); sys.dont_write_bytecode = True
    from ricestudio.palettes import all_palettes
    w = (css_w - gap * (per_row - 1)) / per_row; k = w / CW; h = CH * k; ol = Outline(11.2, 500); body, defs = "", []
    pals = list(all_palettes().values()); order = ["Lantern Tide", "Fjord Morning", "Moss & Stone", "Slate Bauhaus", "Depths", "Energy", "Hell", "Neptune", "Glass"]; pals.sort(key=lambda p: order.index(p["name"]) if p["name"] in order else len(order))
    for n in range(len(pals) + 1):
        X, Y = n % per_row * (w + gap), n // per_row * (h + label + 9); at = f'<g transform="translate({X:.2f} {Y:.2f}) scale({k:.4f})" stroke-linecap="round" fill="none">'
        if n == len(pals):                                       # the empty seat
            more = per_row - 1 - n % per_row; wide = CW + more * (CW + gap / k); mid = round(wide / 2); r = 1.75; W_, H_ = wide - .8, CH - .8; per = 2 * (W_ + H_ - 4 * r) + math.tau * r; m = round(per)
            plus = [(mid + d, CH // 2) for d in range(-3, 4)] + [(mid, CH // 2 + d) for d in range(-3, 4) if d]
            body += at + f'<rect x=".4" y=".4" width="{W_}" height="{H_}" rx="{r}" stroke="{HOT}" stroke-width=".52" stroke-dasharray="0 {per / m:.4f}"/><path stroke="{HOT}" stroke-width=".62" stroke-dasharray="0 1" d="{dots(plus)}"/></g>'
            body += f'<path fill="{HOT}" d="{ol.text("+ your own colours", X + 2, Y + h + 17)}"/>'; continue
        p = pals[n]; bg, fg = p["background"], p["foreground"]; lum = sum(int(bg[i:i + 2], 16) for i in (1, 3, 5)) / 765; ink = lum > .5
        defs.append(f'<pattern id="p{n}" width="1" height="1" patternUnits="userSpaceOnUse"><circle cx=".5" cy=".5" r=".13" fill="{mix(bg, fg, .22 if not ink else .30)}"/></pattern>')
        g = f'<rect width="{CW}" height="{CH}" rx="1.7" fill="{bg}"/><rect x="1" y="1" width="{CW - 2}" height="{CH - 2}" fill="url(#p{n})"/><g stroke-dasharray="0 1" transform="translate(.5 .5)">'
        px, py = CW - R - 5, R + 1.8; i, j, v = planet(px, py, R, .12 + n * .23, ink); lv = np.clip((v ** .85 * 7).astype(int), 0, 6)
        arc = lambda front, how: f'<path transform="translate({px:g} {py:g}) rotate(-17)" d="M{-1.53 * R:.2f} 0A{1.53 * R:.2f} {.39 * R:.2f} 0 0 {1 - front} {1.53 * R:.2f} 0" {how}/>'    # half an orbit; too small for the grid, so it is a real curve
        line = lambda w: f'pathLength="{round(2.97 * R)}" stroke="{p["accent"]}" stroke-width="{w}"'
        g += arc(0, line(.46)) + f'<circle cx="{px:g}" cy="{py:g}" r="{R + .3:g}" fill="{bg}"/>' + "".join(f'<path stroke="{mix(bg, fg, min(1, .25 + .9 * ((q + .5) / 7) ** .8))}" stroke-width="{.26 + .62 * (q + .5) / 7:.2f}" d="{dots(zip(i[lv == q].tolist(), j[lv == q].tolist()))}"/>' for q in range(7) if (lv == q).any())
        g += arc(1, f'stroke="{bg}" stroke-width="1.5" stroke-dasharray="none" stroke-linecap="butt"') + arc(1, line(.68))
        for c in range(6):                                       # the wave carries the six terminal colours, in order
            lv6 = {}
            for q in range(1 + c * (CW - 2) // 6, 1 + (c + 1) * (CW - 2) // 6):
                a = q / (CW * .457) * math.tau + .3; yc = CH - 6.4 + 1.9 * math.sin(a)
                for r in range(CH - 11, CH - 1):
                    I = math.exp(-((r - yc) / 1.35) ** 2)
                    if I > .13: lv6.setdefault(min(3, int(I * 4)), []).append((q, r))
            g += "".join(f'<path stroke="{p[f"color{c + 1}"]}" stroke-width="{.32 + .56 * z / 3:.2f}" d="{dots(cs)}"/>' for z, cs in sorted(lv6.items()))
        body += at + g + f'</g><rect x=".17" y=".17" width="{CW - .34}" height="{CH - .34}" rx="1.6" stroke="#8b949e" stroke-opacity=".38" stroke-width=".2"/></g><path fill="{GREY}" d="{ol.text(p["name"].lower(), X + 2, Y + h + 17)}"/>'
    H = -(-(len(pals) + 1) // per_row) * (h + label + 9) - 12
    return svg(css_w, round(H), "<defs>" + "".join(defs) + "</defs>" + body, "The built-in palettes: " + ", ".join(p["name"].replace("&", "and") for p in pals) + ", or your own colours")

def foot(theme, rows=27):
    """the end of the page: the planet from the title goes down behind the same waves"""
    c = THEMES[theme]; ink = theme == "light"; CX, CY, R = 104, 20, 17; LV = 9; css = [f".g{{stroke:{c['grid']}}}"]
    i, j, v = planet(CX, CY, R, .3, ink); f = np.clip((23.5 - j) / 7, 0, 1); v = v * f * f * (3 - 2 * f); keep = v > .02; i, j, v = i[keep], j[keep], v[keep]; lv = np.clip((v ** .85 * LV).astype(int), 0, LV - 1)
    disc = "".join(f'<path stroke-width="{.2 + .72 * (q + .5) / LV:.2f}" stroke="{mix(c["grid"], c["fg"], min(1, .16 + 1.02 * ((q + .5) / LV) ** .8))}" d="{dots(zip(i[lv == q].tolist(), j[lv == q].tolist()))}"/>' for q in range(LV) if (lv == q).any())
    waves = ""
    for k, w in enumerate([(23.2, 1.5, 36, 2.2, 1.2, 2), (20.6, 2.1, 47, .4, 1.65, 1)]): g, r = wave(k, *w, c["fg"] if k else HOT, "", 12, rows); waves += g; css.append(r)
    lib = ('<linearGradient id="x"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".12" stop-color="#fff"/><stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
           f'<mask id="e" style="mask-type:alpha" maskUnits="userSpaceOnUse" x="0" y="0" width="{COLS}" height="{rows}"><path fill="url(#x)" d="M0 0h{COLS}v{rows}H0z"/></mask>')
    lib += "".join(f'<pattern id="d{k}" width="1" height="1" patternUnits="userSpaceOnUse"><circle cx=".5" cy=".5" r="{r}" fill="{c["grid"]}"/></pattern>' for k, r in enumerate(GRID))
    box = lambda k: f"M{k * 3} {k * 2}h{COLS - k * 6}v{rows - k * 4}h{k * 6 - COLS}z"; body = "".join(f'<path fill="url(#d{k})" fill-rule="evenodd" d="{box(k)}{box(k + 1) if k < len(GRID) - 1 else ""}"/>' for k in range(len(GRID)))
    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}}"); grid = '<g fill="none" stroke-linecap="round" stroke-dasharray="0 1" transform="translate(.5 .5)">'
    return svg(COLS * PX, rows * PX, f'<style>{"".join(css)}</style><defs>{lib}</defs>{body}{grid}{disc}</g><g mask="url(#e)">{grid}{waves}</g></g>', box=f"0 0 {COLS} {rows}")

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "docs/art"; os.makedirs(out, exist_ok=True); MOONS = 9
    files = {f"{n}-{th}": f for th in THEMES for n, f in (("hero", lambda th=th: hero(th)), ("foot", lambda th=th: foot(th)))} | {"palettes": palettes} | {f"moon-{k + 1}": (lambda k=k: moon(k, MOONS)) for k in range(MOONS)}
    for n in sys.argv[2:] or files:
        s = files[n](); open(f"{out}/{n}.svg", "w").write(s); print(f"{n}.svg {len(s) / 1024:.0f} KB")
