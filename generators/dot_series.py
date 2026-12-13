"""Dot series - more wallpapers in the Dot Orbit style: dark background, a grey dot grid, a white
halftone subject and vivid accent dots, with a soft glow. No text.
Every element snaps to one dot grid. Coordinates: u centred (0 = middle), v 0..1 top to bottom,
both in screen heights.

    python generators/dot_series.py out/detailed [circuit signal eclipse globe relief radar]
    DOT_SIZE=1600x900 python generators/dot_series.py /tmp/preview      # quick previews
"""
import sys, os, math, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

SP = 0.0165                       # grid spacing, as Dot Orbit
RMAX = SP * 0.43
RMIN = 0.0012

def hexc(h):
    h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], np.float32) / 255

def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def ramp(stops, t):
    t = np.clip(t, 0, 1); ps = np.array([p for p, _ in stops], np.float32); cs = np.stack([hexc(c) for _, c in stops])
    return np.stack([np.interp(t, ps, cs[:, k]) for k in range(3)], -1).astype(np.float32)

_g = np.random.default_rng(1).random((128, 128)).astype(np.float32)
def noise(x, y, f=1.0, oct=4):
    s = 0; a = 1; n = 0
    for o in range(oct):
        s = s + a * map_coordinates(_g, [np.mod(y * f * 2**o + o * 7.1, 128), np.mod(x * f * 2**o - o * 3.3, 128)], order=3, mode='grid-wrap')
        n += a; a *= .5
    return s / n

BG, DOT, LIT = '#0f1115', '#2a2f38', '#e9edf3'


class Grid:
    """Per-cell dot size and colour, painted in layers."""
    def __init__(self, aspect, base=DOT):
        self.NU, self.NV = int(aspect / 2 / SP) + 3, int(0.5 / SP) + 3
        self.i, self.j = np.meshgrid(np.arange(2 * self.NU + 1), np.arange(2 * self.NV + 1))
        self.u = ((self.i - self.NU) * SP).astype(np.float32); self.v = (0.5 + (self.j - self.NV) * SP).astype(np.float32)
        tex = noise(self.u * 3, self.v * 3)
        self.rad = 0.0019 * (0.75 + 0.6 * tex)
        self.col = np.broadcast_to(hexc(base), self.u.shape + (3,)) * (0.75 + 0.5 * tex)[..., None]
        self.rng = np.random.default_rng(7)

    def cell(self, u, v):
        return round((v - 0.5) / SP) + self.NV, round(u / SP) + self.NU

    def ok(self, j, i): return 0 <= j < self.u.shape[0] and 0 <= i < self.u.shape[1]

    def put(self, mask, rad, col):
        self.rad = np.where(mask, rad, self.rad); self.col = np.where(mask[..., None], col, self.col)

    def grow(self, I, col, lo=RMIN, hi=RMAX):
        r = lo + (hi - lo) * np.clip(I, 0, 1); on = (I > 0.02) & (r > self.rad)
        self.rad = np.where(on, r, self.rad); self.col = np.where(on[..., None], col, self.col)

    def path(self, pts, col, size=1.0, fade=None):
        """Dotted line through a list of (u, v) points; fade(t) 0..1 sets brightness along it."""
        mark = {}
        for a, b in zip(pts, pts[1:]):
            n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / SP * 3))
            for k in range(n + 1):
                t = k / n; u, v = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                mark.setdefault(self.cell(u, v), len(mark))
        total = max(1, len(mark) - 1)
        for (j, i), k in mark.items():
            if not self.ok(j, i): continue
            f = fade(k / total) if fade else 1.0
            self.rad[j, i] = max(self.rad[j, i], 0.0014 + (RMAX * 0.75 - 0.0014) * size * f)
            self.col[j, i] = hexc(col) * (0.3 + 0.7 * f)
        return list(mark)

    def sphere(self, x, y, R, lit=LIT, L=(-0.62, -0.58, 0.30), cool=None):
        """The Dot Orbit planet: dots grow with the light, a cool bounce light on the dark limb."""
        dx, dy = (self.u - x) / R, (self.v - y) / R; d2 = dx * dx + dy * dy; inside = d2 < 1
        z = np.sqrt(np.clip(1 - d2, 0, 1)); L = np.array(L, np.float32); L /= np.linalg.norm(L)
        lam = np.clip(dx * L[0] + dy * L[1] + z * L[2], 0, 1)
        return dx, dy, z, lam, inside, d2


class Canvas:
    def __init__(self, W, H, g, bloom=()):
        self.W, self.H, self.g, self.px = W, H, g, 1 / H
        self.u = ((np.arange(W, dtype=np.float32) - W / 2 + .5) / H)[None, :].repeat(H, 0)
        self.v = ((np.arange(H, dtype=np.float32) + .5) / H)[:, None].repeat(W, 1)
        img = np.broadcast_to(hexc(BG), self.u.shape + (3,)).astype(np.float32).copy()
        for x, y, r, c, k in bloom:
            img += hexc(c) * (np.exp(-np.sqrt((self.u - x) ** 2 + (self.v - y) ** 2) / r) * k)[..., None]
        self.img = img

    def dots(self, glow=0.55):
        g, u, v = self.g, self.u, self.v
        iu = np.clip(np.round(u / SP).astype(np.int32) + g.NU, 0, 2 * g.NU)
        iv = np.clip(np.round((v - 0.5) / SP).astype(np.int32) + g.NV, 0, 2 * g.NV)
        dist = np.sqrt((u - g.u[iv, iu]) ** 2 + (v - g.v[iv, iu]) ** 2)
        a = np.clip(0.5 - (dist - g.rad[iv, iu]) / self.px, 0, 1)[..., None]
        base = self.img
        self.img = base * (1 - a) + g.col[iv, iu] * a
        # glow from bright dots (blurred at quarter size: same look, much faster)
        q = (self.W // 4, self.H // 4)
        small = np.asarray(Image.fromarray((np.clip(self.img - base, 0, 1) * 255).astype(np.uint8)).resize(q, Image.BILINEAR), np.float32) / 255
        small = gaussian_filter(small, (self.H * 0.006 / 4, self.H * 0.006 / 4, 0))
        big = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((self.W, self.H), Image.BILINEAR), np.float32) / 255
        self.img = self.img + big * glow

    def seg(self, x1, y1, x2, y2):
        pxv, pyv = self.u - x1, self.v - y1; bx, by = x2 - x1, y2 - y1
        h = np.clip((pxv * bx + pyv * by) / (bx * bx + by * by), 0, 1)
        return np.sqrt((pxv - bx * h) ** 2 + (pyv - by * h) ** 2)

    def stroke(self, sdf, w, c, alpha):
        aa = np.clip(0.5 - (sdf - w) / self.px, 0, 1)[..., None] * alpha
        self.img = self.img * (1 - aa) + hexc(c) * aa

    def ring(self, x, y, r, c, alpha=0.6, w=0.0007, halo=0.0):
        d = np.sqrt((self.u - x) ** 2 + (self.v - y) ** 2)
        if halo: self.img += hexc(c) * (np.exp(-d / (r * 1.6)) * halo)[..., None]
        self.stroke(np.abs(d - r), w, c, alpha)

    def shadow(self, x, y, r, k=0.92):
        d = np.sqrt((self.u - x) ** 2 + (self.v - y) ** 2)
        self.img = self.img * (1 - k * sst(r, r * 0.8, d))[..., None]

    def finish(self, out):
        u, v = self.u, self.v
        vig = 1 - 0.28 * ((u / (self.W / self.H)) ** 2 * 1.6 + (v - 0.5) ** 2 * 1.2)
        img = self.img * vig[..., None] + np.random.default_rng(3).normal(0, 0.006, (self.H, self.W))[..., None].astype(np.float32)
        im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
        if out.endswith('.jpg'): im.save(out, quality=94, subsampling=0)
        else: im.save(out, optimize=True)


def snap(u, v): return round(u / SP) * SP, 0.5 + round((v - 0.5) / SP) * SP


# ================================================================== scenes
def circuit(W, H, out):
    """A chip on a board: halftone package, pins, routed traces with signals running down a few of them."""
    g = Grid(W / H)
    LIME, CYAN, TRACE = '#b6ff3c', '#2fd6ff', '#4a5262'
    busy = np.zeros(g.u.shape, bool)
    vias = []

    def chip(cx, cy, half, die_col, traces_p):
        cx, cy = snap(cx, cy)
        dx, dy = (g.u - cx) / half, (g.v - cy) / half
        inside = (np.abs(dx) <= 1) & (np.abs(dy) <= 1)
        lam = np.clip(0.75 - 0.25 * dx - 0.3 * dy + 0.12 * noise(g.u * 20, g.v * 20), 0, 1)       # lit from the upper left
        edge = np.maximum(np.abs(dx), np.abs(dy)) > 1 - 1.5 * SP / half                           # bevel
        e = np.where(edge, 0.55 + 0.45 * np.clip(-dx - dy, 0, 1), lam ** 2.2 * 0.75)
        g.put(inside, RMIN + (RMAX - RMIN) * e, ramp([(0, '#3a404c'), (0.6, '#9aa3b2'), (1, LIT)], e))
        die = (np.abs(dx) <= 0.42) & (np.abs(dy) <= 0.42)
        n = noise(g.u * 30, g.v * 30, oct=2)
        g.put(die, RMAX * (0.35 + 0.55 * n), hexc(die_col) * (0.45 + 0.7 * n)[..., None])
        busy[inside] = True
        # pins and traces on every side
        j0, i0 = g.cell(cx, cy); k = int(round(half / SP))
        for side, (sj, si) in enumerate(((0, 1), (0, -1), (1, 0), (-1, 0))):
            for off in range(-k + 2, k - 1, 2):
                j, i = (j0 + off, i0 + si * (k + 1)) if si else (j0 + sj * (k + 1), i0 + off)
                for p in range(2):                                                  # the pin itself
                    jj, ii = j + sj * p, i + si * p
                    if g.ok(jj, ii): g.rad[jj, ii] = RMAX * 0.8; g.col[jj, ii] = hexc('#c4cad4'); busy[jj, ii] = True
                if g.rng.random() > traces_p: continue
                route(j + sj * 2, i + si * 2, sj, si)

    def route(j, i, sj, si):
        cells = []; d = (sj, si); legs = [g.rng.integers(2, 10), g.rng.integers(3, 14), g.rng.integers(12, 60)]
        bend = 1 if g.rng.random() < 0.5 else -1
        for leg, n in enumerate(legs):
            if leg == 1:                                                           # 45 degree jog
                d = (d[0] + d[1] * bend, d[1] + d[0] * bend) if d[0] == 0 or d[1] == 0 else d
            if leg == 2:                                                           # back to straight
                d = (sj, si) if g.rng.random() < 0.6 else ((0, si or bend) if sj else (sj or bend, 0))
            for _ in range(n):
                if not g.ok(j, i) or busy[j, i] or (cells and any(busy[j + a, i + b] for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)) if g.ok(j + a, i + b) and (j + a, i + b) != cells[-1])):
                    break
                cells.append((j, i)); busy[j, i] = True
                j, i = j + d[0], i + d[1]
        if len(cells) < 4: return
        r = g.rng.random(); col = LIME if r < 0.22 else CYAN if r < 0.36 else None
        pulse = g.rng.random()
        for k, (cj, ci) in enumerate(cells):
            t = k / (len(cells) - 1)
            if col:
                f = 0.35 + 0.65 * math.exp(-((t - pulse) / 0.12) ** 2)                # a signal travelling down the trace
                g.rad[cj, ci] = 0.0016 + 0.0026 * f; g.col[cj, ci] = hexc(col) * (0.35 + 0.65 * f)
            else:
                g.rad[cj, ci] = 0.0021; g.col[cj, ci] = hexc(TRACE)
        ej, ei = cells[-1]
        vias.append((float(g.u[ej, ei]), float(g.v[ej, ei]), col or '#8a92a2'))

    chip(0.30, 0.47, 0.17, '#2fd6ff', 1.0)
    chip(-0.55, 0.26, 0.06, '#b6ff3c', 0.9)
    chip(-0.42, 0.74, 0.045, '#2fd6ff', 0.6)
    chip(0.86, 0.80, 0.05, '#b6ff3c', 0.6)
    c = Canvas(W, H, g, bloom=[(0.30, 0.47, 0.4, '#0f2a33', 0.6), (-0.55, 0.26, 0.2, '#1c2a10', 0.4)])
    c.dots(glow=0.6)
    for x, y, col in vias:
        c.ring(x, y, 0.0055, col, 0.75 if col != '#8a92a2' else 0.45, halo=0.12 if col != '#8a92a2' else 0)
    c.finish(out)


def signal(W, H, out):
    """An oscilloscope: graticule, two dotted waveforms and a spectrum along the bottom."""
    g = Grid(W / H)
    ORANGE, BLUE = '#ff6b4a', '#6f8cff'
    # graticule: every 8th row and column a little brighter
    major = ((g.i - g.NU) % 8 == 0) | ((g.j - g.NV) % 8 == 0)
    g.put(major, 0.0024, hexc('#3d4452'))
    # waveforms, Dot Orbit ribbon style
    for k, (y0, amp, f, ph, w, col, env) in enumerate([(0.40, 0.14, 3.2, 0.3, 0.026, ORANGE, 1), (0.44, 0.08, 7.5, 1.8, 0.018, BLUE, 0)]):
        e = (0.35 + 0.65 * np.exp(-((g.u - 0.15) / 0.55) ** 2)) if env else (0.8 + 0.2 * np.sin(g.u * 1.3))
        yc = y0 + amp * e * np.sin(g.u * f * math.pi + ph)
        I = np.exp(-((g.v - yc) / w) ** 2) * (0.5 + 0.5 * sst(-0.6, 0.9, np.sin(g.u * 1.7 + ph)))
        g.grow(I, ramp([(0, DOT), (0.55, col), (1, '#fff4ec' if env else '#e6ebff')], I), hi=RMAX * (1 if env else 0.8))
    # spectrum bars: halftone white columns, accent caps
    base, top = 0.93, 0.62
    h = np.clip(0.55 * noise(g.u * 4, np.zeros_like(g.u) + 3.0, oct=3) * np.exp(-((g.u + 0.1) / 0.9) ** 2) + 0.12 * np.exp(-((g.u - 0.35) / 0.1) ** 2), 0, 1)
    h = (h - h.min()) / (h.max() - h.min()) * (base - top)
    col_on = (g.i % 2 == 0)
    bar = col_on & (g.v <= base) & (g.v >= base - h)
    t = (base - g.v) / np.maximum(h, 1e-3)
    g.put(bar, RMIN + (RMAX * 0.85 - RMIN) * (0.35 + 0.65 * t), ramp([(0, '#5a6170'), (0.75, '#c9ced8'), (1, LIT)], t))
    cap = col_on & (np.abs(g.v - (base - h - SP * 2)) < SP / 2)
    g.put(cap, RMAX * 0.7, hexc(ORANGE))
    # trigger cursor
    tu, _ = snap(-0.45, 0.5)
    cur = (np.abs(g.u - tu) < SP / 2) & (g.v < 0.58) & ((g.j % 2) == 0)
    g.put(cur, 0.0026, hexc('#8a92a2'))
    c = Canvas(W, H, g, bloom=[(0.15, 0.42, 0.45, '#2a1a16', 0.5), (0.0, 0.85, 0.5, '#161d33', 0.4)])
    c.dots(glow=0.6)
    c.finish(out)


def eclipse(W, H, out):
    """A black hole: dark disc, halftone corona, a tilted accretion disk in hot colours."""
    g = Grid(W / H)
    X, Y, R = 0.22, 0.47, 0.17
    dx, dy = g.u - X, g.v - Y; d = np.hypot(dx, dy); ang = np.arctan2(dy, dx)
    # corona with streamers
    stream = 0.55 + 0.45 * noise(np.cos(ang) * 3 + 5, np.sin(ang) * 3 + 5, oct=3) ** 2 * 1.6
    I = np.where(d > R, np.exp(-(d - R) / (0.09 * stream)) * stream, 0)
    g.grow(np.clip(I, 0, 1), ramp([(0, DOT), (0.5, '#9aa3b2'), (1, LIT)], I))
    # accretion disk in its own plane
    th = math.radians(-12); ca, sa = math.cos(th), math.sin(th)
    xd = dx * ca - dy * sa; yd = (dx * sa + dy * ca) / 0.27
    rd = np.hypot(xd, yd)
    band = (rd > R * 1.25) & (rd < R * 3.0)
    t = (rd - R * 1.25) / (R * 1.75)
    dopp = 0.65 + 0.35 * np.clip(-xd / (R * 3), -1, 1)                    # the side coming toward us is brighter
    swirl = 0.75 + 0.25 * np.sin(np.arctan2(yd, xd) * 3 + rd * 60)
    Id = np.where(band, np.clip(1 - t, 0, 1) ** 0.7 * dopp * swirl, 0)
    disk_col = ramp([(0, '#fff3d6'), (0.25, '#ffb020'), (0.6, '#ff4d2e'), (1, '#ff2e88')], t)
    front = yd > 0
    disc = d < R
    # back half of the disk: hidden by the hole; lensed arc above the hole (light bent over the top)
    g.put(band & ~front & ~disc, RMIN + (RMAX - RMIN) * np.clip(Id, 0, 1), disk_col)
    lens = (d > R * 1.02) & (d < R * 1.32) & (dy < 0)
    lt = (d - R * 1.02) / (R * 0.3)
    g.put(lens, RMIN + (RMAX * 0.9 - RMIN) * (1 - lt) * np.clip(-dy / R + 0.2, 0, 1), ramp([(0, '#fff3d6'), (0.5, '#ffb020'), (1, '#ff4d2e')], lt))
    g.put(disc, 0.0007, hexc('#050608'))
    g.put(band & front, RMIN + (RMAX - RMIN) * np.clip(Id, 0, 1), disk_col)
    # photon ring
    pr = (np.abs(d - R) < SP * 0.6)
    g.put(pr & ~(band & front), RMAX * 0.65, hexc('#ffe2b0'))
    # distant stars
    st = (g.rng.random(g.u.shape) < 0.012) & (d > R * 3.2)
    g.put(st, RMAX * g.rng.uniform(0.25, 0.55, g.u.shape), hexc(LIT) * g.rng.uniform(0.5, 1, g.u.shape)[..., None])
    c = Canvas(W, H, g, bloom=[(X, Y, 0.4, '#3a1622', 0.6), (X, Y, 0.2, '#ff6a2a', 0.12)])
    c.shadow(X, Y, R)
    c.dots(glow=0.75)
    c.finish(out)


def globe(W, H, out):
    """A halftone Earth-like planet with network arcs between glowing nodes."""
    g = Grid(W / H)
    CYAN, ORANGE = '#2fd6ff', '#ff8a3d'
    X, Y, R = 0.28, 0.48, 0.31
    dx, dy = (g.u - X) / R, (g.v - Y) / R; d2 = dx * dx + dy * dy; inside = d2 < 1
    z = np.sqrt(np.clip(1 - d2, 0, 1))
    L = np.array([-0.62, -0.58, 0.30]); L /= np.linalg.norm(L)
    lam = np.clip(dx * L[0] + dy * L[1] + z * L[2], 0, 1)
    # rotate the globe a bit so land isn't centred
    rot = 0.5; xs = dx * math.cos(rot) + z * math.sin(rot); zs = -dx * math.sin(rot) + z * math.cos(rot)
    lon = np.arctan2(xs, zs); lat = np.arcsin(np.clip(-dy, -1, 1))
    land = noise(np.cos(lat) * np.cos(lon) * 2.2 + 3, np.cos(lat) * np.sin(lon) * 2.2 + np.sin(lat) * 1.5 + 3, oct=4) > 0.47
    shade = np.clip(0.08 + lam, 0, 1) ** 0.85
    rad_land = 0.0015 + (RMAX - 0.0015) * shade
    rad_sea = 0.0013 + (RMAX * 0.6 - 0.0013) * shade
    col_land = ramp([(0, DOT), (0.6, '#aab2c0'), (1, LIT)], shade)
    col_sea = ramp([(0, '#1a2230'), (0.6, '#3a5f86'), (1, '#7fa8d6')], shade)
    g.put(inside & land, rad_land, col_land)
    g.put(inside & ~land, rad_sea, col_sea)
    # city lights on the night side
    night = inside & land & (lam < 0.12) & (g.rng.random(g.u.shape) < 0.35)
    g.put(night, RMAX * g.rng.uniform(0.3, 0.6, g.u.shape), hexc(ORANGE) * g.rng.uniform(0.6, 1, g.u.shape)[..., None])
    # atmosphere rim + contact shadow
    rim = (d2 >= 1) & (d2 < 1.06)
    g.put(rim, 0.0022, hexc('#3b6a8a'))
    g.rad = np.where((d2 >= 1.06) & (d2 < 1.25), g.rad * 0.45, g.rad)
    # network arcs between points on the visible side
    def p3(lo, la):
        x, y, zz = math.cos(la) * math.sin(lo), -math.sin(la), math.cos(la) * math.cos(lo)
        return np.array([x * math.cos(-rot) + zz * math.sin(-rot), y, -x * math.sin(-rot) + zz * math.cos(-rot)])
    nodes = [p3(*a) for a in [(-0.9, 0.6), (-0.2, 0.35), (0.5, 0.75), (0.3, -0.25), (-0.6, -0.4), (0.9, 0.1), (-1.2, 0.0)]]
    nodes = [n for n in nodes if n[2] > 0.15]
    links = [(0, 1), (1, 2), (1, 3), (3, 4), (2, 5) if len(nodes) > 5 else (0, 2), (0, 4)]
    ends = []
    for a, b in links:
        if a >= len(nodes) or b >= len(nodes): continue
        A, B = nodes[a], nodes[b]; om = math.acos(np.clip(A @ B, -1, 1))
        pts = []
        for t in np.linspace(0, 1, 60):
            p = (math.sin((1 - t) * om) * A + math.sin(t * om) * B) / max(math.sin(om), 1e-6)
            p = p * (1 + 0.28 * math.sin(math.pi * t) * om / 1.5)
            pts.append((X + p[0] * R, Y + p[1] * R))
        g.path(pts, CYAN, size=0.9, fade=lambda t: 0.45 + 0.55 * math.sin(math.pi * t))
        ends += [pts[0], pts[-1]]
    c = Canvas(W, H, g, bloom=[(X, Y, 0.45, '#16203a', 0.55), (X - 0.1, Y - 0.1, 0.25, '#0f2a3a', 0.3)])
    c.dots(glow=0.6)
    for x, y in {snap(*e) for e in ends}:
        c.ring(x, y, 0.006, CYAN, 0.8, halo=0.18)
    c.finish(out)


def relief(W, H, out):
    """A topographic map: halftone hillshade, dotted contour lines and a route between waypoints."""
    g = Grid(W / H)
    AMBER, TEAL = '#ffb020', '#2ee6c8'
    h = noise(g.u * 1.3 + 4, g.v * 1.3 + 2, oct=5)
    h = h + 0.35 * np.exp(-(((g.u - 0.35) / 0.25) ** 2 + ((g.v - 0.42) / 0.2) ** 2))           # a massif right of centre
    h = (h - h.min()) / (h.max() - h.min())
    gy, gx = np.gradient(h)
    shade = np.clip(0.5 - (gx * -0.7 + gy * -0.7) * 14, 0, 1)                              # light from the upper left
    g.grow(shade * 0.55 * (0.4 + 0.6 * h), ramp([(0, DOT), (1, '#8a93a3')], shade), hi=RMAX * 0.7)
    lv = h * 9
    near = np.abs(lv - np.round(lv))
    gm = np.hypot(gx, gy) * 9 + 1e-4
    line = near / gm < 0.42                                                                  # about one dot wide
    index = (np.round(lv) % 5 == 0)
    g.put(line & ~index, 0.0022 + 0.0014 * h, ramp([(0, '#3d4452'), (1, '#8a92a2')], h))
    index = (np.round(lv) % 3 == 0)
    g.put(line & index, 0.0028 + RMAX * 0.45 * h, ramp([(0, '#6a7282'), (1, LIT)], h))
    # summit
    sj, si = np.unravel_index(np.argmax(np.where(np.abs(g.u) < 0.8, h, 0)), h.shape)
    sx, sy = float(g.u[sj, si]), float(g.v[sj, si])
    # route: a smooth curve from the lower left up to the summit
    P0, P1, P2, P3 = (-0.75, 0.86), (-0.35, 0.95), (-0.05, 0.25), (sx, sy)
    pts = []
    for t in np.linspace(0, 1, 200):
        a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; cc = 3 * (1 - t) * t * t; d = t ** 3
        pts.append((a * P0[0] + b * P1[0] + cc * P2[0] + d * P3[0], a * P0[1] + b * P1[1] + cc * P2[1] + d * P3[1]))
    route = g.path(pts, AMBER, size=0.85)
    # a river in the low ground
    rv = [(x, 0.62 + 0.18 * math.sin(x * 2.2 + 1) + 0.05 * math.sin(x * 7)) for x in np.linspace(-1.3, 1.3, 120)]
    g.path(rv, TEAL, size=0.7, fade=lambda t: 0.55 + 0.45 * math.sin(t * 9) ** 2)
    c = Canvas(W, H, g, bloom=[(sx, sy, 0.35, '#2a2210', 0.45), (0, 0.65, 0.5, '#0d2a2a', 0.3)])
    c.dots(glow=0.55)
    wp = [pts[0], pts[70], pts[140]]
    for x, y in wp:
        x, y = snap(x, y); c.ring(x, y, 0.007, AMBER, 0.8)
    x, y = snap(sx, sy)
    c.ring(x, y, 0.009, AMBER, 1.0, halo=0.3); c.ring(x, y, 0.022, AMBER, 0.45); c.ring(x, y, 0.036, AMBER, 0.2)
    c.finish(out)


def radar(W, H, out):
    """A radar scope: range rings, a fading sweep and contacts."""
    g = Grid(W / H)
    GREEN, RED = '#39ff88', '#ff4d6d'
    X, Y, R = 0.26, 0.50, 0.42
    dx, dy = g.u - X, g.v - Y; d = np.hypot(dx, dy); a = np.arctan2(dy, dx)
    inside = d < R
    # range rings and cross hairs
    for rr in (0.105, 0.21, 0.315, R):
        g.put(np.abs(d - rr) < SP * 0.5, 0.0026 if rr < R else 0.0032, hexc('#4a5262' if rr < R else '#7a8292'))
    axes = inside & ((np.abs(dx) < SP / 2) | (np.abs(dy) < SP / 2))
    g.put(axes & ((g.i + g.j) % 2 == 0), 0.0024, hexc('#4a5262'))
    # sweep: bright leading edge, a long fading tail behind it
    s0 = math.radians(-35)
    behind = np.mod(s0 - a, 2 * math.pi)
    tail = np.exp(-behind / 1.3) * inside
    clutter = 0.6 + 0.4 * noise(g.u * 14, g.v * 14, oct=2)
    I = tail * clutter * sst(0.0, 0.08, d)
    g.grow(I, ramp([(0, '#103a22'), (0.6, GREEN), (1, '#d8ffe8')], I), hi=RMAX * 0.95)
    edge = inside & (np.minimum(behind, 2 * math.pi - behind) * d < SP * 0.7) & (behind < 1)
    g.put(edge, RMAX * 0.9, hexc('#d8ffe8'))
    # land returns: blobs in the swept area
    land = (noise(g.u * 5 + 9, g.v * 5 + 2, oct=3) > 0.56) & inside & (d > 0.15)
    g.grow(land * (0.25 + 0.6 * tail), ramp([(0, '#1f5a36'), (1, '#a8ffcb')], tail), hi=RMAX * 0.8)
    c = Canvas(W, H, g, bloom=[(X, Y, 0.45, '#0e2a1a', 0.6)])
    c.dots(glow=0.65)
    # contacts: rings and short heading lines
    for (r_, an, col, hd) in [(0.27, -0.55, GREEN, 0.8), (0.18, -1.1, GREEN, 2.4), (0.36, -0.2, RED, 3.4), (0.12, 0.6, GREEN, 1.6)]:
        x, y = snap(X + r_ * math.cos(an), Y + r_ * math.sin(an))
        c.ring(x, y, 0.006, col, 0.95, halo=0.25); c.ring(x, y, 0.014, col, 0.35)
        c.stroke(c.seg(x, y, x + 0.03 * math.cos(hd), y + 0.03 * math.sin(hd)), 0.0006, col, 0.7)
    c.finish(out)


SCENES = {'circuit': circuit, 'signal': signal, 'eclipse': eclipse, 'globe': globe, 'relief': relief, 'radar': radar}

if __name__ == '__main__':
    o = sys.argv[1]; os.makedirs(o, exist_ok=True)
    names = sys.argv[2:] or list(SCENES)
    size = os.environ.get('DOT_SIZE')
    for n in names:
        if size:
            w, h = map(int, size.split('x')); SCENES[n](w, h, f'{o}/dot-{n}.jpg')
        else:
            SCENES[n](3840, 2160, f'{o}/dot-{n}-4k.jpg')
            SCENES[n](3440, 1440, f'{o}/dot-{n}-ultrawide.jpg')
        print('ok', n)
