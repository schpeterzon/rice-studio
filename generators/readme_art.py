"""The drawn parts of the README, in the look of Rice Studio itself: the animated title, the marks in front of the headings, the palette cards and the footer.
Everything is plain SVG: no scripts, no fonts, no bitmaps. Every card is dark on purpose, like the app and its icon, so one file fits a light and a dark page.

    python generators/readme_art.py docs/art          # needs numpy, scipy, fonttools with brotli, and pillow
"""
import io, math, os, sys
import numpy as np
from scipy.ndimage import map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__)); STUDIO = os.environ.get("RICE_STUDIO") or os.path.join(HERE, "..", "studio"); FONTS = os.path.join(STUDIO, "ricestudio/web/fonts")
W = 846                                          # the width of a README on github.com
HOT = "#ff6b4a"
# the same planets as in the app (web/gfx.js): body from light to dark, dots from dark to light, orbit, tilt, glow
WORLDS = [
    ("Orbit", ["#aab8e6", "#6274b4", "#1d2750", "#0c1124"], "#5468a6", "#ffffff", "#7f9cf5", 17, "#6f8cff"),
    ("Night", ["#8fa2e8", "#35448f", "#0d1433", "#070a1a"], "#33407e", "#f5ecd6", "#7f9cf5", -14, "#5f78e0"),
    ("Day", ["#f2f8fb", "#bcd6e4", "#7ba3bd", "#466f8c"], "#8fb4c9", "#ffffff", "#f0c987", 9, "#bcd9ea"),
    ("Moss", ["#c4cba6", "#7c8d6c", "#36463a", "#18211b"], "#5d6f56", "#f0e6c8", "#d2b36b", 24, "#93a681"),
    ("Slate", ["#cdbd97", "#7a7f80", "#3a444e", "#1a2027"], "#626f7b", "#f3e3b9", "#d9796a", -20, "#9aa4ae"),
]

def num(v, n=2):
    s = f"{v:.{n}f}".rstrip("0").rstrip(".") if n else str(round(v)); return "0" if s in ("-0", "") else s.replace("0.", ".", 1) if s.startswith(("0.", "-0.")) else s

def mix(a, b, t):
    t = min(1, max(0, t)); return "#" + "".join(f"{round(int(a[k:k + 2], 16) * (1 - t) + int(b[k:k + 2], 16) * t):02x}" for k in (1, 3, 5))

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

# ---------------------------------------------------------------- planets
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
def planet(cx, cy, R, turn, ink=False, light=(-.62, -.58, .42)):
    j, i = np.mgrid[math.floor(cy - R):math.ceil(cy + R) + 1, math.floor(cx - R):math.ceil(cx + R) + 1]
    x, y = (i - cx) / R, (j - cy) / R; keep = x * x + y * y < 1; i, j, x, y = i[keep], j[keep], x[keep], y[keep]
    z = np.sqrt(1 - x * x - y * y); L = np.array(light); L = L / np.linalg.norm(L); lam = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
    t = math.radians(-14); xr, yr = x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)
    tex = surface(np.arctan2(xr, z) + turn * PERIOD, np.arcsin(np.clip(yr, -1, 1)), PERIOD)
    band = .5 + .5 * np.sin((yr * 5.2 + 1.5 * (tex - .5)) * math.pi)
    albedo = .50 + .50 * np.clip((tex - .32) / .36, 0, 1) + .20 * band
    v = np.clip(lam * albedo * 1.2, 0, 1)
    if ink: v = np.clip(1 - np.clip(lam, 0, 1) ** .8 * (.40 + .66 * albedo), .04, 1)      # on paper the shadow carries the dots
    return i, j, v

def orbit(rx, ry, n):
    """n points with the same distance to each other, from the right end over the front (y > 0) and round the back"""
    t = np.linspace(0, math.tau, 7201); x, y = rx * np.cos(t), ry * np.sin(t); s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))]); at = np.interp(np.arange(n) / n * s[-1], s, t)
    return [(rx * math.cos(a), ry * math.sin(a), a) for a in at]

# ---------------------------------------------------------------- letters
def font(name, wght, size, **axes):
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    from PIL import ImageFont
    f = TTFont(os.path.join(FONTS, name + ".woff2")); f.flavor = None; f = instantiateVariableFont(f, {a.axisTag: axes.get(a.axisTag, wght if a.axisTag == "wght" else a.defaultValue) for a in f["fvar"].axes}) if "fvar" in f else f
    b = io.BytesIO(); f.save(b); b.seek(0); return f, ImageFont.truetype(b, size)

def halftone(text, size, cell, track=-.02):
    """a word as the app writes it: every dot is as large as the letter covers its cell -> {dot size: cells}, width"""
    from PIL import Image, ImageDraw
    k = 8; _, f = font("Geist", 700, size * k); im = Image.new("L", (size * k * 6, round(size * 1.3) * k), 0); d = ImageDraw.Draw(im); x = 0
    for a, b in zip(text, text[1:] + " "): d.text((x, size * .9 * k), a, font=f, fill=255, anchor="ls"); x += f.getlength(a + b) - f.getlength(b) + track * size * k
    A = np.asarray(im, np.float32) / 255; e = cell * k; out = {}
    for j in range(int(A.shape[0] // e)):
        for i in range(int(x // e) + 2):
            a = A[int(j * e):int((j + 1) * e), int(i * e):int((i + 1) * e)]; a = a.mean() if a.size else 0
            if a >= .2: out.setdefault(round(2 * (.18 + .33 * math.sqrt(a)) * 16) / 16, []).append((i, j))
    return out, x / k

class Outline:
    """text as shapes, because an SVG inside an <img> can't load fonts"""
    def __init__(self, size, wght=500, name="InstrumentSans"):
        self.f, self.pil = font(name, wght, 1000); self.s = size / self.f["head"].unitsPerEm; self.size = size; self.cmap, self.gs = self.f.getBestCmap(), self.f.getGlyphSet()
    def width(self, t): return self.pil.getlength(t) * self.size / 1000
    def text(self, t, x, y, nd=2):
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen
        out = ""
        for k, ch in enumerate(t):
            if ch != " ": pen = SVGPathPen(self.gs, ntos=lambda v: num(v, nd)); self.gs[self.cmap[ord(ch)]].draw(TransformPen(pen, (self.s, 0, 0, -self.s, x + self.width(t[:k + 1]) - self.width(ch), y))); out += pen.getCommands()
        return out

# ---------------------------------------------------------------- pieces
def svg(w, h, body, label="", box=None, more=""): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box or f"0 0 {w} {h}"}" width="{w}" height="{h}" role="img" aria-label="{label}"{more}>{body}</svg>'
def linear(id, stops, box="", more=""): return f'<linearGradient id="{id}"{box}{more}>' + "".join(f'<stop offset="{num(o)}" stop-color="{c}"' + (f' stop-opacity="{num(a[0], 3)}"' if a else "") + "/>" for o, c, *a in stops) + "</linearGradient>"
def radial(id, stops, box=""): return f'<radialGradient id="{id}"{box}>' + "".join(f'<stop offset="{num(o)}" stop-color="{c}"' + (f' stop-opacity="{num(a[0], 3)}"' if a else "") + "/>" for o, c, *a in stops) + "</radialGradient>"
def ball(id, body, at=(0, .3, .62, 1)): return linear(id, [(o, c) for o, c in zip(at, body)], ' x1=".12" y1=".12" x2=".88" y2=".88"')
GRID = 'fill="none" stroke-linecap="round" stroke-dasharray="0 1"'

def card(w, h, r=12):
    """the app's window: near black with navy light from above, and a thin bright edge"""
    return (linear("t", [(0, "#1a2140"), (.42, "#0f1322"), (1, "#0a0c12")], ' x1=".62" y1="0" x2=".5" y2="1"') + linear("e", [(0, "#fff", .17), (1, "#fff", .05)], ' x1="0" y1="0" x2="0" y2="1"') + f'<clipPath id="card"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>',
            f'<rect width="{w}" height="{h}" rx="{r}" fill="url(#t)"/>', f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="url(#e)"/>')

# ---------------------------------------------------------------- the title
# A browser repaints the whole picture whenever something in it changes, so everything moves on one clock of twenty steps a second,
# and what stands still sits in one tile per world, which the browser keeps as a picture instead of drawing 2,500 dots again.
TICK = 1 / 20; LAP = 5.0; T = LAP * len(WORLDS); HIT = 3.0        # the hot dot goes round once per world; it lands at HIT
def hero(H=400):
    pct = lambda t: num(t / T * 100, 3) + "%"; n = len(WORLDS); css, lib, tile = [], "", ""
    CX, CY, R, s = 630, 198, 122, 7.5                               # the planet: place, radius, distance of its dots
    RX, RY, laps = R * 1.52, R * .485, round(LAP / TICK); hit = [k * LAP + HIT for k in range(n)]   # at hit[k] world k gives way to world k + 1
    a, back, edge = card(W, H); lib += a
    path = orbit(RX, RY, laps); rest = min(range(laps), key=lambda k: abs(path[k][2] - math.radians(42)))                    # where the dot lands, and stays when nothing may move
    def land(k): t = math.radians(WORLDS[k][5]); x, y, _ = path[rest]; return CX + x * math.cos(t) - y * math.sin(t), CY + x * math.sin(t) + y * math.cos(t)
    WAVE, reach = 27, 800                                           # the wave from there: steps, and how far it gets

    # ---- a field of dots that thins out around the planet, and the name
    g = 9; field = {}
    for j in range(H // g + 1):
        for i in range(W // g + 1):
            v = 1 - (math.hypot(i * g + g / 2 - CX, (j * g + g / 2 - CY) * 1.12) - R) / 215
            if .1 < v < 1.02: field.setdefault(round(v ** 1.3 * 6), []).append((i, j))
    field.pop(0, None); lib += f'<g id="field" transform="scale({g}) translate(.5 .5)" {GRID} opacity=".42">' + "".join(f'<path stroke-width="{num(.1 + .33 * q / 6)}" d="{dots(c)}"/>' for q, c in sorted(field.items())) + "</g>"
    size, cell, left = 134, 6, 44; name, rows = "", [("Rice", 32), ("Studio", 146)]
    lib += linear("n", [(0, "#ffffff"), (.35, "#eef1fa"), (1, "#7886b4")], f' gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{num(400 / cell)}" y2="{num(250 / cell)}"')
    for text, y in rows:
        d, _ = halftone(text, size, cell); down = round((y - rows[0][1]) / cell); name += "".join(f'<path stroke-width="{num(q, 3)}" d="{dots([(i, j + down) for i, j in c])}"/>' for q, c in sorted(d.items()))
    lib += f'<g id="name" transform="translate({left + cell / 2 - .06 * size:.1f} {rows[0][1] + cell / 2:g}) scale({cell})" {GRID}>{name}</g><mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}" style="mask-type:alpha"><use href="#name" stroke="#fff"/></mask>'

    # ---- the worlds, one on top of the other. A new one appears inside a circle that grows from where the dot landed
    ground = balls = rings = letters = ""
    for k, w in enumerate(WORLDS):
        lib += ball(f"b{k}", w[1]) + ball(f"B{k}", w[1], (0, .26, .55, .9)) + radial(f"h{k}", [(0, w[6], .42), (.45, w[6], .2), (.72, w[6], .06), (1, w[6], 0)])
        lib += f'<pattern id="t{k}" width="{W}" height="{H}" patternUnits="userSpaceOnUse">{back}<circle cx="{CX}" cy="{CY}" r="{R * 2.3:.0f}" fill="url(#h{k})"/><use href="#field" stroke="{w[6]}"/><use href="#name" stroke="url(#n)"/></pattern>'
        lib += f'<pattern id="d{k}" width="{g}" height="{g}" patternUnits="userSpaceOnUse"><circle cx="{g / 2}" cy="{g / 2}" r="1.9" fill="{w[4]}"/></pattern>'
    for k in range(n + 1):                                          # the first world comes twice, so that the loop closes
        born, dies = hit[k - 1] if k else 0, hit[k] + WAVE * TICK if k < n else T; both = [f'<rect class="w{k}" width="{W}" height="{H}" fill="url(#t{k % n})"/>', f'<circle class="w{k}" cx="{CX}" cy="{CY}" r="{R}" fill="url(#B{k % n})"/>']
        css.append(f".w{k}{{{'visibility:hidden;' if k else ''}animation:w{k} {T:g}s step-end infinite}}@keyframes w{k}{{" + (f"0%{{visibility:hidden}}{pct(born)}{{visibility:visible}}" if k else "0%{visibility:visible}") + (f"{pct(dies)},to{{visibility:hidden}}" if k < n else "") + "}")
        if k:
            x, y = land(k - 1); c = WORLDS[k % n][4]; at = f'cx="{x:.1f}" cy="{y:.1f}" r="1"'; lib += f'<clipPath id="k{k}"><circle class="k k{k}" {at}/></clipPath>'; both = [f'<g clip-path="url(#k{k})">{b}</g>' for b in both]
            css.append(f"@keyframes k{k}{{0%{{r:4px}}{pct(born)}{{r:4px;animation-timing-function:steps({WAVE})}}{pct(born + WAVE * TICK)},to{{r:{reach}px}}}}.k{k}{{animation-name:k{k}}}"
                       f"@keyframes s{k}{{0%,to{{visibility:hidden}}{pct(born)}{{visibility:visible}}{pct(born + WAVE * TICK)}{{visibility:hidden}}}}.s{k}{{animation-name:s{k}}}")
            ring = lambda paint, o: f'<g class="s s{k}">' + "".join(f'<circle {at} stroke="{paint}" stroke-width="{w}" stroke-opacity="{a}"/>' for w, a in o) + "</g>"
            rings += ring(f"url(#d{k % n})", ((26, .55), (70, .4))); letters += ring(c, ((36, .75), (90, .45)))
        ground += both[0]; balls += both[1]
    css[:0] = [f".k{{animation:{T:g}s step-end infinite}}.s{{visibility:hidden;fill:none;animation:{T:g}s step-end infinite}}.s circle{{animation:r {LAP:g}s linear {num(HIT - LAP)}s infinite}}",
            f"@keyframes r{{0%{{r:4px;opacity:1;animation-timing-function:steps({WAVE})}}{num(WAVE * TICK / LAP * 100, 3)}%,to{{r:{reach}px;opacity:0}}}}"]

    # ---- the orbit: its far half goes behind the planet. It leans differently in every world
    half = {0: [], 1: []}
    for x, y, t in path: half[0 if math.sin(t) >= 0 else 1].append(f"M{x:.1f} {y:.1f}h.1")
    lib += radial("g", [(0, HOT, .62), (1, HOT, 0)])
    def side(b): return f'<g class="o"><path d="{"".join(half[b])}" stroke-width="{3.4 if b else 4.4}" opacity="{.5 if b else 1}"/><g class="v{b}"><g class="m"><circle r="26" fill="url(#g)"/><circle r="9" fill="{HOT}"/></g></g></g>'
    spot = lambda k: f"transform:translate({path[k][0]:.1f}px,{path[k][1]:.1f}px)"; lean = lambda deg, col: f"transform:translate({CX}px,{CY}px) rotate({num(deg)}deg);stroke:{col}"
    seq = [(rest - round(HIT / TICK) + k) % laps for k in range(laps)]; front = [math.sin(path[k][2]) >= 0 for k in seq]
    css += [f".o{{fill:none;stroke-linecap:round;{lean(WORLDS[0][5], WORLDS[0][4])};animation:o {T:g}s step-end infinite}}.m{{stroke:none;{spot(rest)};animation:m {LAP:g}s step-end infinite}}.v1{{visibility:hidden}}",
            f"@keyframes o{{0%,to{{{lean(WORLDS[0][5], WORLDS[0][4])}}}" + "".join(f"{pct(hit[k] + j * TICK)}{{{lean(a[5] + (b[5] - a[5]) * (1 - (1 - (j + 1) / 18) ** 3), mix(a[4], b[4], (j + 1) / 8))}}}" for k, (a, b) in enumerate(zip(WORLDS, WORLDS[1:] + WORLDS[:1])) for j in range(18)) + "}",
            "@keyframes m{" + "".join(f"{num(k / laps * 100, 2)}%{{{spot(p)}}}" for k, p in enumerate(seq)) + "}"]
    css += [f".v{b}{{animation:v{b} {LAP:g}s step-end infinite}}@keyframes v{b}{{" + "".join(f"{num(k / laps * 100, 2)}%{{visibility:{'visible' if front[k] != bool(b) else 'hidden'}}}" for k in range(laps) if k == 0 or front[k] != front[k - 1]) + "}" for b in (0, 1)]

    # ---- the surface of the planet: 60 drawn pictures, a third of a turn
    N, LV, r = 60, 7, R / s - .06; frames = ""; names = "abcdefg"
    for f in range(N):
        i, j, v = planet(0, 0, r, f / N); lv = np.clip((v ** .9 * LV).astype(int), 0, LV - 1)
        frames += f'<g class="f" style="--n:{f}">' + "".join(f'<path class="l{q}" d="{dots(zip(i[lv == q].tolist(), j[lv == q].tolist()))}"/>' for q in range(LV) if (lv == q).any()) + "</g>"
    shade = lambda k, q: mix(WORLDS[k % n][2], WORLDS[k % n][3], ((q + .6) / LV) ** .8 * 1.12)
    tones = lambda k, t=0: ";".join(f"--{names[q]}:{mix(shade(k, q), shade(k + 1, q), t)}" for q in range(LV))
    css += [f".l{q}{{stroke-width:{num(2 * (.13 + .37 * ((q + .5) / LV) ** .75))};stroke:var(--{names[q]})}}" for q in range(LV)]
    css += [f".f{{visibility:hidden;animation:f {N * TICK * 2:g}s step-end calc(var(--n)*{num(TICK * 2)}s - {N * TICK * 2:g}s) infinite}}.f:first-child{{visibility:visible}}@keyframes f{{0%{{visibility:visible}}{num(100 / N, 4)}%,to{{visibility:hidden}}}}",
            f".p{{{tones(0)};animation:p {T:g}s step-end infinite}}@keyframes p{{0%,to{{{tones(0)}}}" + "".join(f"{pct(hit[k] + z * 2 * TICK)}{{{tones(k, (z + 1) / 5)}}}" for k in range(n) for z in range(5)) + "}"]
    body = f'{ground}{rings}<g mask="url(#m)">{letters}</g>{side(1)}{balls}<g class="p" transform="translate({CX} {CY}) scale({s})" {GRID}>{frames}</g>{side(0)}'

    # ---- the five looks
    ol = Outline(14.5, 500); x, y = left + 13, H - 50
    for k, w in enumerate(WORLDS):
        on, off = hit[k - 1] + .2 if k else hit[-1] + .2, hit[k] + .2; css.append(f"@keyframes y{k}{{0%,to{{fill-opacity:{.46 if k else 1}}}" + "".join(f"{pct(t)}{{fill-opacity:{v}}}" for t, v in sorted([(on, 1), (off, .46)])) + "}")
        arc = lambda sweep, wide, o: f'<path transform="rotate({w[5]})" d="M-13.2 0A13.2 4.1 0 0 {sweep} 13.2 0" fill="none" stroke="{w[4]}" stroke-width="{wide}" stroke-linecap="round" stroke-dasharray="0 2.6" opacity="{o}"/>'
        body += f'<g transform="translate({x:.1f} {y})">{arc(1, 1.6, .55)}<circle r="8.4" fill="url(#b{k})"/>{arc(0, 1.9, 1)}</g><path class="y" style="animation-name:y{k}" fill-opacity="{.46 if k else 1}" d="{ol.text(w[0], x + 20, y + 5)}"/>'; x += ol.width(w[0]) + 46
    css += [f".y{{fill:#f4f6fb;animation:{T:g}s step-end infinite}}", "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"]
    return svg(W, H, f'<style>{"".join(css)}</style><defs>{lib}</defs><g clip-path="url(#card)">{body}</g>{edge}', "Rice Studio")

# ---------------------------------------------------------------- the small ones
GREY = "#737c88"                                                   # can be read on white and on GitHub's dark grey, so one file is enough
def mark(k, n, w=30, h=30, R=7.6):
    """the planet of the icon in front of a heading. Its hot dot moves along the orbit from section to section"""
    name, body, lo, hi, ring, tilt, _ = WORLDS[0]; rx, ry = 13, 4.3; a = math.pi * (1 - k / (n - 1)); s = 2.35; lv = {}
    i, j = np.mgrid[-3:4, -3:4]; keep = np.hypot(i, j) * s < R - .7; L = np.array([-.6, -.6, .5]); L /= np.linalg.norm(L)
    for x, y in zip(i[keep].tolist(), j[keep].tolist()): q = max(0, (x * L[0] + y * L[1]) * s / R + math.sqrt(1 - (x * x + y * y) * s * s / R / R) * L[2]); lv.setdefault(round(q ** .8 * 5), []).append((x, y))
    arc = lambda sweep, wide, o: f'<path d="M{-rx} 0A{rx} {ry} 0 0 {sweep} {rx} 0" fill="none" stroke="#6f8cff" stroke-width="{wide}" stroke-linecap="round" stroke-dasharray="0 2.62" opacity="{o}"/>'
    disc = f'<g transform="scale({s})" {GRID}>' + "".join(f'<path stroke="{mix(lo, hi, q / 5 * 1.15)}" stroke-width="{num(.24 + .62 * q / 5)}" d="{dots(c)}"/>' for q, c in sorted(lv.items())) + "</g>"
    return svg(w, h, f'<defs>{ball("b", body)}</defs><g transform="translate(15 15) rotate({tilt})">{arc(1, 1.5, .6)}</g><g transform="translate(15 15)"><circle r="{R}" fill="url(#b)"/>{disc}</g>'
               f'<g transform="translate(15 15) rotate({tilt})">{arc(0, 1.8, 1)}<circle cx="{num(rx * math.cos(a))}" cy="{num(ry * math.sin(a))}" r="2.7" fill="{HOT}"/></g>')

def foot(H=190):
    """the end of the page: low over the same planet, with the hot dot going down"""
    name, body, lo, hi, ring, tilt, glow = WORLDS[0]; a, back, edge = card(W, H); R, cx, top, s = 1150, 400, 62, 7.5; cy = top + R; lv = {}; LV = 8
    for j in range(math.ceil(H / s)):
        for i in range(math.ceil(W / s)):
            x, y = (i + .5) * s, (j + .5) * s; d = R - math.hypot(x - cx, y - cy)
            if d < 3: continue
            tex = float(surface(np.array([x / 330]), np.array([y / 210 + 2]), PERIOD * 3)[0]); v = (math.exp(-d / 58) * .95 + .10) * (.35 + .65 * math.exp(-((x - 300) / 330) ** 2)) * (.55 + .9 * min(1, max(0, (tex - .3) / .4)))
            if v > .05: lv.setdefault(min(LV - 1, int(min(1, v) ** .8 * LV)), []).append((i, j))
    sky = f' gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{R + 120}"'; e = R / (R + 120)
    lib = a + radial("s", [(0, glow, 0), (e - .001, glow, .5), (e + .02, glow, .2), (e + .055, glow, .05), (1, glow, 0)], sky) + radial("p", [(.94, "#0c1124"), (.975, "#1d2750"), (.994, "#4a5a9c"), (1, "#aab8e6")], f' gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{R}"')
    lib += linear("f", [(0, "#0a0c12", 0), (.45, "#0a0c12", .12), (1, "#0a0c12", .95)], ' x1="0" y1="0" x2="0" y2="1"') + radial("g", [(0, HOT, .62), (1, HOT, 0)])
    hx, hy = 652, cy - math.sqrt((R + 26) ** 2 - (652 - cx) ** 2); path = "".join(f"M{cx + (R + 26) * math.sin(t):.1f} {cy - (R + 26) * math.cos(t):.1f}h.1" for t in np.arange(-.36, .40, 9 / (R + 26)))
    dotsy = "".join(f'<path stroke-width="{num(.2 + .74 * (q + .5) / LV)}" stroke="{mix(lo, hi, ((q + .5) / LV) ** .8 * 1.1)}" d="{dots(c)}"/>' for q, c in sorted(lv.items()))
    return svg(W, H, f'<defs>{lib}</defs><g clip-path="url(#card)">{back}<rect width="{W}" height="{H}" fill="url(#s)"/><circle cx="{cx}" cy="{cy}" r="{R}" fill="url(#p)"/><g transform="scale({s}) translate(.5 .5)" {GRID}>{dotsy}</g><rect y="{top - 8}" width="{W}" height="{H}" fill="url(#f)"/>'
               f'<path d="{path}" fill="none" stroke="{ring}" stroke-width="3.4" stroke-linecap="round" opacity=".8"/><circle cx="{hx}" cy="{hy:.1f}" r="26" fill="url(#g)"/><circle cx="{hx}" cy="{hy:.1f}" r="9" fill="{HOT}"/></g>{edge}')

def palettes(css_w=846, per_row=6, gap=12, label=25, CW=36, CH=25, R=6.2):
    """every built-in palette, wearing the same little planet. Your own fills what is left of the last row."""
    sys.path.insert(0, STUDIO); sys.dont_write_bytecode = True
    from ricestudio.palettes import all_palettes
    w = (css_w - gap * (per_row - 1)) / per_row; k = w / CW; h = CH * k; ol = Outline(13.5, 500); body, defs = "", []
    pals = list(all_palettes().values()); order = ["Lantern Tide", "Fjord Morning", "Moss & Stone", "Slate Bauhaus", "Depths", "Energy", "Hell", "Neptune", "Glass"]; pals.sort(key=lambda p: order.index(p["name"]) if p["name"] in order else len(order))
    for n in range(len(pals) + 1):
        X, Y = n % per_row * (w + gap), n // per_row * (h + label + 9); at = f'<g transform="translate({X:.2f} {Y:.2f}) scale({k:.4f})" stroke-linecap="round" fill="none">'
        if n == len(pals):                                       # the empty seat
            more = per_row - 1 - n % per_row; wide = CW + more * (CW + gap / k); mid = round(wide / 2); r = 1.75; W_, H_ = wide - .8, CH - .8; per = 2 * (W_ + H_ - 4 * r) + math.tau * r; m = round(per)
            plus = [(mid + d, CH // 2) for d in range(-3, 4)] + [(mid, CH // 2 + d) for d in range(-3, 4) if d]
            body += at + f'<rect x=".4" y=".4" width="{W_}" height="{H_}" rx="{r}" stroke="{HOT}" stroke-width=".52" stroke-dasharray="0 {per / m:.4f}"/><path stroke="{HOT}" stroke-width=".62" stroke-dasharray="0 1" d="{dots(plus)}"/></g>'
            body += f'<path fill="{HOT}" d="{ol.text("Your own colours", X + 1, Y + h + 17)}"/>'; continue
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
        body += at + g + f'</g><rect x=".17" y=".17" width="{CW - .34}" height="{CH - .34}" rx="1.6" stroke="#8b949e" stroke-opacity=".38" stroke-width=".2"/></g><path fill="{GREY}" d="{ol.text(p["name"], X + 1, Y + h + 17)}"/>'
    H = -(-(len(pals) + 1) // per_row) * (h + label + 9) - 12
    return svg(css_w, round(H), "<defs>" + "".join(defs) + "</defs>" + body, "The built-in palettes: " + ", ".join(p["name"].replace("&", "and") for p in pals) + ", or your own colours")

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "docs/art"; os.makedirs(out, exist_ok=True); MARKS = 9
    files = {"hero": hero, "foot": foot, "palettes": palettes} | {f"mark-{k + 1}": (lambda k=k: mark(k, MARKS)) for k in range(MARKS)}
    for n in sys.argv[2:] or files:
        s = files[n](); open(f"{out}/{n}.svg", "w").write(s); print(f"{n}.svg {len(s) / 1024:.0f} KB")
