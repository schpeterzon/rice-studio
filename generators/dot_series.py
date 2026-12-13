"""Dot series - more wallpapers in the Dot Orbit style: dark background, a grey dot grid, a white
halftone subject and vivid accent dots, with a soft glow. No text.
Every element snaps to one dot grid. Coordinates: u centred (0 = middle), v 0..1 top to bottom,
both in screen heights.

    python generators/dot_series.py out/detailed [signal eclipse globe radar terrain skyline station turbine]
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


def radar(W, H, out):
    """A radar scope: range rings, a fading sweep and contacts."""
    g = Grid(W / H)
    GREEN, RED = '#39ff88', '#ff4d6d'
    X, Y, R = 0.26, 0.50, 0.42
    dx, dy = g.u - X, g.v - Y; d = np.hypot(dx, dy); a = np.arctan2(dy, dx)
    inside = d < R
    g.put(inside, 0.0021, hexc('#163322'))                                   # phosphor screen
    # range rings and cross hairs
    for rr in (0.105, 0.21, 0.315, R):
        g.put(np.abs(d - rr) < SP * 0.5, 0.0028 if rr < R else 0.0036, hexc('#3f7a55' if rr < R else '#9aa3b2'))
    axes = inside & ((np.abs(dx) < SP / 2) | (np.abs(dy) < SP / 2))
    g.put(axes & ((g.i + g.j) % 2 == 0), 0.0026, hexc('#3f7a55'))
    # sweep: bright leading edge, a long fading tail behind it
    s0 = math.radians(-35)
    behind = np.mod(s0 - a, 2 * math.pi)
    tail = np.exp(-behind / 1.8) * inside
    clutter = 0.6 + 0.4 * noise(g.u * 14, g.v * 14, oct=2)
    I = tail * clutter * sst(0.0, 0.08, d)
    g.grow(I, ramp([(0, '#103a22'), (0.6, GREEN), (1, '#d8ffe8')], I), hi=RMAX * 0.95)
    edge = inside & (np.minimum(behind, 2 * math.pi - behind) * d < SP * 0.7) & (behind < 1)
    g.put(edge, RMAX * 0.9, hexc('#d8ffe8'))
    # land returns: blobs in the swept area
    land = (noise(g.u * 5 + 9, g.v * 5 + 2, oct=3) > 0.56) & inside & (d > 0.15)
    g.grow(land * (0.4 + 0.6 * tail), ramp([(0, '#2a7a4a'), (1, '#e0fff0')], tail), hi=RMAX * 0.9)
    c = Canvas(W, H, g, bloom=[(X, Y, 0.45, '#0e2a1a', 0.6)])
    c.dots(glow=0.65)
    # contacts: rings and short heading lines
    for (r_, an, col, hd) in [(0.27, -0.55, GREEN, 0.8), (0.18, -1.1, GREEN, 2.4), (0.36, -0.2, RED, 3.4), (0.12, 0.6, GREEN, 1.6)]:
        x, y = snap(X + r_ * math.cos(an), Y + r_ * math.sin(an))
        c.ring(x, y, 0.008, col, 1.0, halo=0.35); c.ring(x, y, 0.02, col, 0.45); c.ring(x, y, 0.032, col, 0.18)
        c.stroke(c.seg(x, y, x + 0.03 * math.cos(hd), y + 0.03 * math.sin(hd)), 0.0006, col, 0.7)
    c.finish(out)


def ball(g, x, y, R, stops, cool='#6f8cff', tex=0.0, L=(-0.62, -0.58, 0.30)):
    """The Dot Orbit planet: dots grow with the light, a cool bounce light on the dark limb."""
    dx, dy = (g.u - x) / R, (g.v - y) / R; d2 = dx * dx + dy * dy; inside = d2 < 1
    z = np.sqrt(np.clip(1 - d2, 0, 1)); L = np.array(L, np.float32); L /= np.linalg.norm(L)
    lam = np.clip(dx * L[0] + dy * L[1] + z * L[2], 0, 1)
    if tex: lam = np.clip(lam * (1 - tex + tex * 1.6 * noise(dx * 3 + x * 9, dy * 3 + y * 9)), 0, 1)
    back = (1 - z) ** 1.6 * np.clip(-(dx * L[0] + dy * L[1]) * 1.2, 0, 1) * 0.55
    col = ramp(stops, lam) + hexc(cool) * back[..., None] * 0.9
    rad = np.maximum(0.0012 + (RMAX - 0.0012) * lam ** 0.9, 0.0017 + back * RMAX * 0.5)
    g.put(inside, rad, col)
    g.rad = np.where((d2 >= 1) & (d2 < 1.22), g.rad * 0.45, g.rad)
    return lam, inside, dx, dy, d2

WHITE_BALL = [(0, DOT), (0.55, '#9aa3b2'), (1, LIT)]


def terrain(W, H, out):
    """A mountain range in halftone under a big moon, an orange trajectory arcing over it."""
    g = Grid(W / H)
    MX, MY, MR = 0.36, 0.27, 0.17
    ball(g, MX, MY, MR, WHITE_BALL, tex=0.25)
    hz, camH = 0.62, 0.55
    def hfun(x, z):
        n = noise(x * 0.32 + 5, z * 0.32 + 1 + 0 * x, oct=5)
        r = 1 - np.abs(2 * n - 1)
        return r ** 2.2 * (0.05 + 0.95 * sst(1.5, 7, z)) * 2.1
    u = g.u[0]; top = np.full(u.shape, 9.0)
    lamg = np.zeros(g.u.shape, np.float32); dep = np.zeros(g.u.shape, np.float32); hg = np.zeros(g.u.shape, np.float32)
    hit = np.zeros(g.u.shape, bool)
    for z in np.geomspace(0.3, 40, 700):
        x = u * z; h = hfun(x, z)
        vs = hz + (camH - h) / z * 0.9
        m = (g.v >= vs[None, :]) & (g.v < top[None, :])
        if m.any():
            dhdx = (hfun(x + 0.04, z) - h) / 0.04; dhdz = (hfun(x, z + 0.06) - h) / 0.06
            lam = np.clip(0.12 - 0.9 * dhdx + 0.3 * dhdz + 0.45 * h, 0, 1)        # moonlight from the upper left
            lamg = np.where(m, lam[None, :], lamg); dep = np.where(m, z, dep); hg = np.where(m, h[None, :], hg)
            hit |= m
        top = np.minimum(top, vs)
    fog = np.exp(-dep / 10)
    I = lamg * (0.45 + 0.55 * fog) * (0.25 + 0.75 * sst(0.5, 4, dep))
    col = ramp([(0, '#232833'), (0.5, '#7d8698'), (1, LIT)], I) * (0.75 + 0.25 * fog)[..., None]
    col = np.where((hg > 1.3)[..., None] & (lamg > 0.45)[..., None], hexc(LIT) * (0.6 + 0.4 * fog)[..., None], col)   # snow caps
    g.put(hit, RMIN + (RMAX - RMIN) * np.clip(I, 0, 1) ** 1.1, col)
    # trajectory: a tilted ellipse, behind the moon and the mountains where they cover it
    th = math.radians(-9); ca, sa = math.cos(th), math.sin(th); A, B = 0.62, 0.11
    ci = lambda uu: int(np.clip(round(uu / SP) + g.NU, 0, len(top) - 1))
    for t in np.linspace(0, 2 * math.pi, 3000, endpoint=False):
        ex, ey = A * math.cos(t), B * math.sin(t)
        px, py = MX + ex * ca + ey * sa, MY + 0.05 - ex * sa + ey * ca
        if ey < 0 and (px - MX) ** 2 + (py - MY) ** 2 < MR * MR: continue
        if py >= top[ci(px)]: continue
        j, i = g.cell(px, py)
        if g.ok(j, i):
            f = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t))
            g.rad[j, i] = 0.0016 + 0.0026 * f; g.col[j, i] = hexc('#ff6b4a') * (0.35 + 0.65 * f)
    st = (g.rng.random(g.u.shape) < 0.012) & ~hit & (((g.u - MX) ** 2 + (g.v - MY) ** 2) > (MR * 1.3) ** 2)
    g.put(st, RMAX * g.rng.uniform(0.2, 0.45, g.u.shape), hexc(LIT) * g.rng.uniform(0.4, 0.9, g.u.shape)[..., None])
    c = Canvas(W, H, g, bloom=[(MX, MY, 0.45, '#16203a', 0.6), (0, hz, 0.6, '#1a1f30', 0.4)])
    c.dots(glow=0.55)
    t = math.radians(62); ex, ey = A * math.cos(t), B * math.sin(t)
    fx, fy = snap(MX + ex * ca + ey * sa, MY + 0.05 - ex * sa + ey * ca)
    c.ring(fx, fy, 0.0085, '#ff6b4a', 1.0, halo=0.35); c.ring(fx, fy, 0.022, '#ff6b4a', 0.5); c.ring(fx, fy, 0.034, '#ff6b4a', 0.2)
    c.finish(out)


def skyline(W, H, out):
    """A city at night: halftone towers with lit windows, a moon, light trails along the bottom."""
    g = Grid(W / H)
    rng = np.random.default_rng(5)
    ball(g, 0.52, 0.22, 0.10, WHITE_BALL, tex=0.2)
    aw = W / H / 2; GROUND = 0.9
    beacons = []
    for layer, (tmin, tmax, shade, wmin, wmax, p) in enumerate([(0.30, 0.55, 0.45, 4, 9, 0.2), (0.45, 0.78, 1.0, 3, 8, 0.3)]):
        x = round((-aw - 0.06) / SP) * SP
        while x < aw + 0.06:
            w = int(rng.integers(wmin, wmax)) * SP; topv = 0.5 + round((rng.uniform(tmin, tmax) - 0.5) / SP) * SP
            if layer == 1 and abs(x - 0.25) < 0.2: topv = max(topv, 0.5 + round((rng.uniform(0.6, 0.78) - 0.5) / SP) * SP)   # leave the moon visible
            m = (g.u >= x - SP / 2) & (g.u < x + w - SP / 2) & (g.v >= topv - SP / 2) & (g.v < GROUND)
            rel = (g.u - x) / w
            lam = shade * (0.25 + 0.55 * (1 - rel) ** 1.5) * (0.8 + 0.2 * noise(g.u * 30, g.v * 30, oct=1))
            g.put(m, 0.0019 + (RMAX * 0.72 - 0.0019) * lam, ramp([(0, '#232833'), (0.6, '#6a7282'), (1, '#b8c0cc')], lam))
            i0, j0 = g.cell(x, topv)[1], g.cell(x, topv)[0]
            win = m & ((g.i - i0) % 2 == 1) & ((g.j - j0) % 2 == 1) & (g.u > x) & (g.u < x + w - SP * 1.4)
            on = win & (rng.random(g.u.shape) < p)
            warm = rng.random(g.u.shape) < 0.7
            wc = np.where(warm[..., None], hexc('#ffd9a0'), hexc('#bfe3ff')) * (0.55 + 0.45 * shade) * rng.uniform(0.6, 1, g.u.shape)[..., None]
            g.put(on, RMAX * (0.45 + 0.35 * rng.random(g.u.shape)) * shade ** 0.5, wc)
            edge = m & (np.abs(g.u - x) < SP / 2)
            g.put(edge & (g.j % 2 == 0), 0.0016, hexc('#14171d'))
            if layer == 1 and topv < 0.56 and w >= 4 * SP:
                bx, by = snap(x + (w // SP // 2) * SP, topv)
                g.path([(bx, by), (bx, by - 0.05)], '#8a92a2', size=0.45)
                beacons.append((bx, by - 0.05 - SP))
            x += w + int(rng.integers(0, 2)) * SP
    # light trails along the street
    for yl, c0, c1, ph in [(0.925, '#ff6b4a', '#ffd0b0', 0.3), (0.955, '#6f8cff', '#e6ebff', 2.1)]:
        I = np.exp(-((g.v - yl) / 0.007) ** 2) * (0.35 + 0.65 * sst(-0.4, 0.9, np.sin(g.u * 6 + ph)))
        g.grow(I, ramp([(0, DOT), (0.6, c0), (1, c1)], I))
    st = (g.rng.random(g.u.shape) < 0.01) & (g.v < 0.4) & (g.rad < 0.0025)
    g.put(st, RMAX * g.rng.uniform(0.2, 0.4, g.u.shape), hexc(LIT) * g.rng.uniform(0.4, 0.8, g.u.shape)[..., None])
    c = Canvas(W, H, g, bloom=[(0.52, 0.22, 0.3, '#16203a', 0.5), (0, 0.95, 0.5, '#3a1a12', 0.45), (0.4, 0.7, 0.6, '#141a2e', 0.4)])
    c.dots(glow=0.6)
    for bx, by in beacons:
        c.ring(bx, by, 0.004, '#ff4d6d', 0.9, halo=0.3)
    c.finish(out)


def station(W, H, out):
    """A ring station over a planet's limb: halftone torus, solar wings, an atmosphere catching the sun."""
    g = Grid(W / H)
    CYAN, ORANGE = '#2fd6ff', '#ff8a3d'
    PX, PY, PR = -0.25, 1.78, 1.18
    lam, inside, dx, dy, d2 = ball(g, PX, PY, PR, [(0, '#1a2030'), (0.5, '#4a6a90'), (0.85, '#b8d4f0'), (1, LIT)], tex=0.35, L=(-0.75, -0.6, 0.2))
    d = np.sqrt(d2)
    atm = (d >= 1) & (d < 1 + 1.3 * SP / PR)
    side = np.clip((g.u - PX) / PR, -1, 1)
    g.put(atm, RMAX * 0.6, ramp([(0, ORANGE), (0.45, '#ffd08a'), (0.55, CYAN), (1, '#1f6aa0')], 0.5 + 0.5 * side * 1.6))
    halo = (d >= 1 + 1.3 * SP / PR) & (d < 1 + 3 * SP / PR)
    g.put(halo, 0.0024, ramp([(0, '#7a3a1a'), (0.5, '#1f4a6a'), (1, '#16283a')], 0.5 + 0.5 * side * 1.6))
    CX, CY = 0.36, 0.30
    th = math.radians(-16); ca, sa = math.cos(th), math.sin(th); K = 0.38; Rr, wr = 0.2, 0.026
    ex_, ey_ = g.u - CX, g.v - CY
    xd = ex_ * ca - ey_ * sa; yd = (ex_ * sa + ey_ * ca) / K; rd = np.hypot(xd, yd); ang = np.arctan2(yd, xd)
    ringm = np.abs(rd - Rr) < wr
    seg = np.mod(ang * 16 / (2 * math.pi), 1) < 0.86
    rl = np.clip(0.55 - 0.45 * xd / Rr * 0.8 + 0.25 * (np.abs(rd - Rr) / wr < 0.4), 0, 1) * np.where(seg, 1, 0.35)
    rcol = ramp(WHITE_BALL, rl); rrad = 0.0015 + (RMAX - 0.0015) * rl
    front = yd > 0
    g.put(ringm & ~front, rrad * 0.85, rcol * 0.8)
    maj = (ca, -sa); up = (-sa, -ca)
    def to_scr(a, b): return CX + a * maj[0] + b * up[0], CY + a * maj[1] + b * up[1]
    # a truss through the hub along the ring's long axis, solar wings at both ends
    for sgn in (1, -1):
        e = to_scr(0.36 * sgn, 0)
        g.path([to_scr(0.03 * sgn, 0), e], '#c4cad4', size=0.6)
        pa = (g.u - e[0]) * maj[0] + (g.v - e[1]) * maj[1]; pb = (g.u - e[0]) * up[0] + (g.v - e[1]) * up[1]
        wing = (np.abs(pa) < 0.032) & (np.abs(pb) > 0.012) & (np.abs(pb) < 0.15)
        frame = np.mod((np.abs(pb) - 0.012) / 0.138 * 5, 1) < 0.18
        lit = np.clip(0.75 + pb * 2.5 - pa * 4, 0.2, 1)
        g.put(wing & ~frame, RMAX * (0.5 + 0.35 * lit), ramp([(0, '#0f2a6a'), (0.6, '#2a6cff'), (1, '#8fc4ff')], lit))
        g.put(wing & frame, 0.0024, hexc('#8a92a2'))
    # spokes
    for t in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4):
        xa, ya = Rr * math.cos(t), Rr * math.sin(t) * K
        g.path([(CX, CY), (CX + xa * ca + ya * sa, CY - xa * sa + ya * ca)], '#9aa3b2', size=0.55)
    ball(g, CX, CY, 0.04, WHITE_BALL)
    g.put(ringm & front, rrad, rcol)
    lights = ringm & front & ~seg & (g.rng.random(g.u.shape) < 0.5)
    g.put(lights, RMAX * 0.55, hexc(ORANGE))
    st = (g.rng.random(g.u.shape) < 0.012) & ~inside & (d > 1.05) & (g.rad < 0.0025)
    g.put(st, RMAX * g.rng.uniform(0.2, 0.45, g.u.shape), hexc(LIT) * g.rng.uniform(0.4, 0.9, g.u.shape)[..., None])
    c = Canvas(W, H, g, bloom=[(CX, CY, 0.4, '#16203a', 0.55), (PX - 0.6, 0.62, 0.35, '#5a2a10', 0.35), (0.6, 0.62, 0.4, '#0f3a5a', 0.35)])
    c.dots(glow=0.6)
    c.finish(out)


def turbine(W, H, out):
    """A jet engine fan, head on: halftone blades, a spiral-marked spinner, a hot accent lip."""
    g = Grid(W / H)
    ORANGE, CYAN = '#ff6b4a', '#2fd6ff'
    X, Y, R = 0.30, 0.50, 0.37
    dx, dy = g.u - X, g.v - Y; d = np.hypot(dx, dy); r = d / R; th = np.arctan2(dy, dx)
    light = np.clip(0.55 - 0.45 * (dx * 0.7 + dy * 0.7) / np.maximum(d, 1e-4), 0, 1)
    cowl = (r >= 1.03) & (r < 1.2)
    ct = (r - 1.03) / 0.17
    cl = np.clip(light * (0.55 + 0.45 * np.sin(ct * math.pi)), 0, 1)
    g.put(cowl, 0.0014 + (RMAX - 0.0014) * cl, ramp(WHITE_BALL, cl))
    lip = (r >= 0.985) & (r < 1.03)
    g.put(lip, RMAX * 0.65, ramp([(0, '#7a2a1a'), (1, ORANGE)], 0.4 + 0.6 * light))
    g.rad = np.where((r >= 1.2) & (r < 1.3), g.rad * 0.45, g.rad)
    N = 18
    blades = (r >= 0.2) & (r < 0.985)
    ph = np.mod((th + 1.1 * r) * N / (2 * math.pi), 1)
    on = ph < 0.6
    t = ph / 0.6
    bl = np.clip(((1 - t) ** 0.7 * 0.75 + 0.15) * (0.55 + 0.6 * light) * (0.6 + 0.5 * r), 0, 1)
    g.put(blades & on, 0.0013 + (RMAX - 0.0013) * bl, ramp(WHITE_BALL, bl))
    gap = blades & ~on
    gi = np.clip((1 - r) * 0.9, 0, 1) * (0.5 + 0.5 * np.sin((1 - ph) * math.pi))
    g.put(gap, 0.0012 + RMAX * 0.5 * gi, ramp([(0, '#0b1820'), (0.6, '#0f5a7a'), (1, CYAN)], gi))
    spin = r < 0.2
    z = np.sqrt(np.clip(1 - (r / 0.2) ** 2, 0, 1))
    sl = np.clip(0.3 + 0.6 * light * z + 0.2 * z, 0, 1)
    mark = np.mod((th + r * 22) / (2 * math.pi), 1) < 0.5
    g.put(spin, 0.0013 + (RMAX - 0.0013) * sl, np.where(mark[..., None], ramp(WHITE_BALL, sl), ramp([(0, '#1a1e26'), (1, '#4d5464')], sl)))
    c = Canvas(W, H, g, bloom=[(X, Y, 0.5, '#0f2a3a', 0.6), (X, Y, 0.15, '#0f4a5a', 0.3)])
    c.dots(glow=0.6)
    c.finish(out)


SCENES = {'signal': signal, 'eclipse': eclipse, 'globe': globe, 'radar': radar, 'terrain': terrain, 'skyline': skyline, 'station': station, 'turbine': turbine}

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
