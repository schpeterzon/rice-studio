"""'Dot Pop' - bright, cheerful companions to Dot Orbit. Everything snaps to one dot grid; each dot
gets a size and a colour, then a soft glow, a vignette and a few HUD details are added on top.
Coordinates: u centred (0 = middle), v 0..1 top to bottom, both in screen heights.

    python generators/dot_pop.py out/detailed [scene ...]      # bloom sunrise candy rainbow ribbons swirl
"""
import sys, os, math, numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates

SP = 0.0165                       # grid spacing, as Dot Orbit
RMAX = SP * 0.45                  # biggest dot
RMIN = 0.0011

def hexc(h):
    h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], np.float32) / 255

def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def ramp(stops, t):
    """Colour gradient: stops = [(pos, '#hex'), ...], t any shape -> t.shape + (3,)."""
    t = np.clip(t, 0, 1); ps = np.array([p for p, _ in stops], np.float32); cs = np.stack([hexc(c) for _, c in stops])
    return np.stack([np.interp(t, ps, cs[:, k]) for k in range(3)], -1).astype(np.float32)

_g = np.random.default_rng(1).random((128, 128)).astype(np.float32)
def noise(x, y, f=1.0, oct=4):
    s = 0; a = 1; n = 0
    for o in range(oct):
        s = s + a * map_coordinates(_g, [np.mod(y * f * 2**o + o * 7.1, 128), np.mod(x * f * 2**o - o * 3.3, 128)], order=3, mode='grid-wrap')
        n += a; a *= .5
    return s / n


class Grid:
    """Per-cell dot size and colour. Scenes paint into it; later layers win where their dots are bigger."""
    def __init__(self, aspect, base_col, base_rad=0.0019):
        self.NU, self.NV = int(aspect / 2 / SP) + 3, int(0.5 / SP) + 3
        iu, iv = np.arange(-self.NU, self.NU + 1), np.arange(-self.NV, self.NV + 1)
        self.u, self.v = np.meshgrid(iu * SP, 0.5 + iv * SP)
        self.u = self.u.astype(np.float32); self.v = self.v.astype(np.float32)
        tex = noise(self.u * 3, self.v * 3)
        self.rad = base_rad * (0.75 + 0.6 * tex)
        self.col = np.broadcast_to(hexc(base_col), self.u.shape + (3,)) * (0.75 + 0.5 * tex)[..., None]
        self.rng = np.random.default_rng(11)

    def grow(self, I, col, lo=RMIN, hi=RMAX, mask=None):
        """Dots of strength I (0..1) in colour col; replace where they are bigger than what is there."""
        r = lo + (hi - lo) * np.clip(I, 0, 1)
        on = (I > 0.02) & (r > self.rad)
        if mask is not None: on &= mask
        self.rad = np.where(on, r, self.rad); self.col = np.where(on[..., None], col, self.col)

    def put(self, mask, rad, col):
        """Force these dots (used for solid shapes that hide what is behind them)."""
        self.rad = np.where(mask, rad, self.rad); self.col = np.where(mask[..., None], col, self.col)

    def sphere(self, x, y, R, stops, L=(-0.6, -0.62, 0.5), rim='#ffffff', rim_k=0.5, bands=0.0):
        """Halftone ball lit from L; colour from stops by brightness."""
        dx, dy = (self.u - x) / R, (self.v - y) / R; d2 = dx * dx + dy * dy; inside = d2 < 1
        z = np.sqrt(np.clip(1 - d2, 0, 1)); L = np.array(L, np.float32); L /= np.linalg.norm(L)
        lam = np.clip(dx * L[0] + dy * L[1] + z * L[2], 0, 1)
        if bands: lam = np.clip(lam * (0.88 + bands * np.sin((dy * 7 + 0.8 * noise(dx * 2 + x * 9, dy * 4)) * math.pi)), 0, 1)
        back = (1 - z) ** 1.6 * np.clip(-(dx * L[0] + dy * L[1]) * 1.2, 0, 1) * rim_k     # bounce light on the dark side
        col = ramp(stops, lam ** 0.9) + hexc(rim) * back[..., None] * 0.8
        rad = np.maximum(0.0016 + (RMAX - 0.0016) * lam ** 0.8, 0.0017 + back * RMAX * 0.6)
        self.put(inside, rad, col)
        self.rad = np.where((d2 >= 1) & (d2 < 1.25), self.rad * 0.45, self.rad)          # contact shadow
        return inside

    def ellipse_path(self, x, y, A, B, tilt, col, hide=None, width=1.0, lo=0.35):
        """A dotted orbit / ring: mark grid cells along a tilted ellipse; the far side can hide behind a ball."""
        th = math.radians(tilt); ca, sa = math.cos(th), math.sin(th)
        mark = np.zeros(self.u.shape, np.float32)
        for t in np.linspace(0, 2 * math.pi, 5000, endpoint=False):
            ex, ey = A * math.cos(t), B * math.sin(t)
            px, py = x + ex * ca + ey * sa, y - ex * sa + ey * ca
            if hide and ey < 0 and (px - hide[0]) ** 2 + (py - hide[1]) ** 2 < hide[2] ** 2: continue
            j, i = round((py - 0.5) / SP) + self.NV, round(px / SP) + self.NU
            if 0 <= j < mark.shape[0] and 0 <= i < mark.shape[1]:
                mark[j, i] = max(mark[j, i], lo + (1 - lo) * (0.5 + 0.5 * math.sin(t)))
        on = mark > 0
        self.put(on, 0.0016 + 0.0028 * width * mark, hexc(col) * (0.4 + 0.6 * mark)[..., None] if isinstance(col, str) else col)
        return mark

    def confetti(self, p, colours, area=None, lo=0.45, hi=0.95):
        hit = self.rng.random(self.u.shape) < p
        if area is not None: hit &= area
        k = self.rng.integers(0, len(colours), self.u.shape)
        pal = np.stack([hexc(c) for c in colours])
        self.put(hit, RMAX * (lo + (hi - lo) * self.rng.random(self.u.shape)), pal[k])


class Canvas:
    """Turns a Grid into pixels and adds the vector extras (strokes, sparkles, labels)."""
    def __init__(self, W, H, g, bg):
        self.W, self.H, self.g = W, H, g
        self.u = ((np.arange(W, dtype=np.float32) - W / 2 + .5) / H)[None, :].repeat(H, 0)
        self.v = ((np.arange(H, dtype=np.float32) + .5) / H)[:, None].repeat(W, 1)
        self.px = 1 / H
        self.img = bg(self.u, self.v).astype(np.float32)

    def dots(self, glow=0.55, glow_r=0.006):
        g, u, v = self.g, self.u, self.v
        iu = np.clip(np.round(u / SP).astype(np.int32) + g.NU, 0, 2 * g.NU)
        iv = np.clip(np.round((v - 0.5) / SP).astype(np.int32) + g.NV, 0, 2 * g.NV)
        cu, cv = g.u[iv, iu], g.v[iv, iu]
        dist = np.sqrt((u - cu) ** 2 + (v - cv) ** 2)
        a = np.clip(0.5 - (dist - g.rad[iv, iu]) / self.px, 0, 1)[..., None]
        base = self.img.copy()
        self.img = base * (1 - a) + g.col[iv, iu] * a
        if glow:
            s = max(1, int(round(self.H * glow_r / 4)))                 # blur a quarter-size copy: same look, much faster
            small = np.asarray(Image.fromarray((np.clip(self.img - base, 0, 1) * 255).astype(np.uint8)).resize((self.W // 4, self.H // 4), Image.BILINEAR), np.float32) / 255
            small = gaussian_filter(small, (s, s, 0))
            big = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((self.W, self.H), Image.BILINEAR), np.float32) / 255
            self.img = self.img + big * glow

    def seg(self, x1, y1, x2, y2):
        pxv, pyv = self.u - x1, self.v - y1; bx, by = x2 - x1, y2 - y1
        h = np.clip((pxv * bx + pyv * by) / (bx * bx + by * by), 0, 1)
        return np.sqrt((pxv - bx * h) ** 2 + (pyv - by * h) ** 2)

    def stroke(self, sdf, w, c, alpha):
        aa = np.clip(0.5 - (sdf - w) / self.px, 0, 1)[..., None] * alpha
        self.img = self.img * (1 - aa) + hexc(c) * aa

    def sparkle(self, x, y, s, c, alpha=0.9):
        """A four-point twinkle."""
        x, y = snap(x, y)
        d = np.sqrt((self.u - x) ** 2 + (self.v - y) ** 2)
        self.img += hexc(c) * (np.exp(-d / (s * 0.5)) * 0.35 * alpha)[..., None]
        for dx, dy in ((s, 0), (0, s)):
            ax, ay = np.abs(self.u - x), np.abs(self.v - y)
            sd = (ax if dx else ay) / (s if dx else s) + (ay if dx else ax) / (s * 0.09)
            self.img = self.img * 1 + hexc(c) * (np.clip(1.0 - sd, 0, 1) ** 1.2 * alpha)[..., None]

    def hud(self, title, sub, note, note_col, ink='#e9edf3', dim='#7c8494', ruler=True):
        a_w = self.W / self.H / 2
        for cx_, cy_ in [(-a_w + 0.06, 0.06), (a_w - 0.06, 0.06), (-a_w + 0.06, 0.94), (a_w - 0.06, 0.94)]:
            cx_, cy_ = snap(cx_, cy_)
            self.stroke(self.seg(cx_ - 0.012, cy_, cx_ + 0.012, cy_), 0.0005, ink, 0.5)
            self.stroke(self.seg(cx_, cy_ - 0.012, cx_, cy_ + 0.012), 0.0005, ink, 0.5)
        rx, ry = snap(-a_w + 0.11, 0.93)
        if ruler:
            self.stroke(self.seg(rx, ry, rx + SP * 10, ry), 0.0005, ink, 0.45)
            for i in range(11):
                hgt = 0.008 if i % 5 == 0 else 0.004
                self.stroke(self.seg(rx + SP * i, ry, rx + SP * i, ry - hgt), 0.0005, ink, 0.45)
        self.labels = (title, sub, note, note_col, ink, dim, rx, ry, ruler)

    def finish(self, out, vignette=0.28, grain=0.006, extra_text=()):
        u, v = self.u, self.v
        vig = 1 - vignette * ((u / (self.W / self.H)) ** 2 * 1.6 + (v - 0.5) ** 2 * 1.2)
        img = self.img * vig[..., None] + np.random.default_rng(3).normal(0, grain, (self.H, self.W))[..., None].astype(np.float32)
        im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
        dr = ImageDraw.Draw(im); S = self.H / 2160
        F = lambda s, b=False: ImageFont.truetype(font(b), int(s * S))
        toPx = lambda x, y: (int(self.W / 2 + x * self.H), int(y * self.H))
        title, sub, note, note_col, ink, dim, rx, ry, ruler = self.labels
        rgba = lambda c: tuple(int(x * 255) for x in hexc(c)) + (255,)
        a_w = self.W / self.H / 2
        tlx, tly = toPx(-a_w + 0.085, 0.045)
        dr.text((tlx, tly), title, font=F(34, True), fill=rgba(ink))
        dr.text((tlx, tly + int(46 * S)), sub, font=F(26), fill=rgba(dim))
        brx, bry = toPx(a_w - 0.085, 0.925)
        w2 = dr.textlength(note, font=F(26, True))
        dr.text((brx - w2, bry - int(42 * S)), note, font=F(26, True), fill=rgba(note_col))
        if ruler:
            sx_, sy_ = toPx(rx, ry + 0.008)
            dr.text((sx_, sy_), '0      5      10', font=F(22), fill=rgba(dim))
        for (x, y), text, size, bold, col in extra_text:
            dr.text(toPx(x, y), text, font=F(size, bold), fill=rgba(col))
        if out.endswith('.jpg'): im.save(out, quality=94, subsampling=0)
        else: im.save(out, optimize=True)


def snap(x, y): return round(x / SP) * SP, 0.5 + round((y - 0.5) / SP) * SP

def font(bold):
    for d in (os.environ.get('DOT_FONT_DIR', ''), '/usr/share/fonts/fira-code', '/usr/share/fonts/truetype/firacode', os.path.expanduser('~/.local/share/fonts')):
        f = os.path.join(d, 'FiraCode-Bold.ttf' if bold else 'FiraCode-Regular.ttf')
        if os.path.exists(f): return f
    from PIL import ImageFont as _F
    for cand in ('DejaVuSansMono-Bold.ttf' if bold else 'DejaVuSansMono.ttf',):
        try: _F.truetype(cand, 10); return cand
        except OSError: pass
    import subprocess
    return subprocess.run(['fc-match', '-f', '%{file}', 'monospace:bold' if bold else 'monospace'], capture_output=True, text=True).stdout


def bg_glow(base, spots):
    """Flat background plus soft coloured blooms: spots = [(x, y, radius, '#hex', strength)]."""
    def f(u, v):
        img = np.broadcast_to(hexc(base), u.shape + (3,)).astype(np.float32).copy()
        for x, y, r, c, k in spots:
            img += hexc(c) * (np.exp(-np.sqrt((u - x) ** 2 + (v - y) ** 2) / r) * k)[..., None]
        return img
    return f


# ================================================================== scenes
def bloom(W, H, out):
    """A big halftone flower with little ones and confetti on deep plum."""
    g = Grid(W / H, '#3a2550')
    def flower(x, y, R, n, stops, centre, rot=0.0):
        dx, dy = g.u - x, g.v - y; r = np.hypot(dx, dy); th = np.arctan2(dy, dx) + rot
        petal = np.abs(np.cos(n * th / 2))
        edge = R * (0.42 + 0.58 * petal ** 0.55)
        inside = r < edge
        t = r / edge                                                       # 0 centre .. 1 tip
        vein = petal ** 6                                                  # brighter down the middle of each petal
        I = (0.55 + 0.35 * vein + 0.25 * (1 - t)) * sst(1.02, 0.86, t) + 0.12
        lit = np.clip(0.75 + 0.35 * (-dx * 0.6 - dy * 0.7) / R, 0.4, 1.15)   # light from the upper left
        col = ramp(stops, t) * lit[..., None]
        g.put(inside, RMIN + (RMAX - RMIN) * np.clip(I * lit, 0, 1), col)
        c = r < R * 0.24                                                   # seed head
        seeds = 0.65 + 0.35 * np.cos(r / (R * 0.24) * 9 - th * 2)
        g.put(c, RMAX * (0.55 + 0.4 * seeds), ramp(centre, r / (R * 0.24)) * (0.85 + 0.25 * seeds)[..., None])
        g.rad = np.where((r >= edge) & (r < edge + SP * 1.2), g.rad * 0.45, g.rad)
    g.confetti(0.022, ['#ff5d8f', '#ffd23f', '#3ddcb4', '#5aa9ff', '#b48cff', '#ff8a3d'], lo=0.35, hi=0.75)
    # swirling dotted stems
    for k, (x0, y0, amp, f, ph, w, c) in enumerate([(0.0, 0.90, 0.05, 1.7, 0.3, 0.020, '#3ddcb4'), (0.0, 0.96, 0.04, 2.6, 2.0, 0.016, '#8ef08a')]):
        yc = y0 + amp * np.sin(g.u * f * math.pi + ph)
        I = np.exp(-((g.v - yc) / w) ** 2) * (0.5 + 0.5 * sst(-0.3, 0.7, np.sin(g.u * 2.2 + ph)))
        g.grow(I, ramp([(0, '#1d6b62'), (1, c)], I), hi=RMAX * 0.85)
    flower(0.36, 0.50, 0.36, 8, [(0, '#ffd1e3'), (0.35, '#ff5d8f'), (1, '#ff8a3d')], [(0, '#fff3b0'), (1, '#ffb020')], rot=0.2)
    flower(-0.52, 0.30, 0.15, 6, [(0, '#d9fff3'), (0.4, '#3ddcb4'), (1, '#1aa7c9')], [(0, '#fff7c2'), (1, '#ff8a3d')], rot=0.5)
    flower(-0.22, 0.74, 0.11, 5, [(0, '#efe3ff'), (0.4, '#b48cff'), (1, '#7a5cff')], [(0, '#fff7c2'), (1, '#ffd23f')], rot=1.1)
    flower(0.86, 0.20, 0.09, 7, [(0, '#fff6c9'), (0.4, '#ffd23f'), (1, '#ff9f1c')], [(0, '#ffe0ef'), (1, '#ff5d8f')], rot=0.0)
    flower(-0.82, 0.74, 0.12, 6, [(0, '#dff1ff'), (0.4, '#5aa9ff'), (1, '#3a6bff')], [(0, '#fff3b0'), (1, '#ffd23f')], rot=0.9)
    flower(0.88, 0.80, 0.07, 5, [(0, '#ffe3d1'), (0.4, '#ff8a3d'), (1, '#ff5d5d')], [(0, '#fff3b0'), (1, '#ffd23f')], rot=0.4)
    c = Canvas(W, H, g, bg_glow('#160d22', [(0.36, 0.5, 0.45, '#5a1f4a', 0.55), (-0.52, 0.3, 0.25, '#103d48', 0.4)]))
    c.dots(glow=0.6)
    for x, y, s, col in [(-0.30, 0.16, 0.028, '#fff3b0'), (0.70, 0.62, 0.022, '#ffd1e3'), (-0.70, 0.50, 0.018, '#d9fff3'), (0.05, 0.13, 0.016, '#ffffff')]:
        c.sparkle(x, y, s, col)
    c.hud('DOT/BLOOM', 'petal grid 16.5 mrad  ·  frame 012', '● IN BLOOM', '#ff5d8f', dim='#9a86ad', ruler=False)
    c.finish(out)


def sunrise(W, H, out):
    """A striped halftone sun rising over a dotted sea, candy-coloured hills either side."""
    g = Grid(W / H, '#3d2a6b')
    HZ = 0.66
    sky = g.v < HZ
    # stars
    tw = g.rng.random(g.u.shape)
    g.grow(np.where(sky & (tw < 0.05), (1 - g.v / HZ) * tw / 0.05, 0), hexc('#fff1c9'), hi=RMAX * 0.55)
    # sky dots fade warm toward the horizon
    warm = sst(0.15, HZ, g.v)
    g.col = np.where(sky[..., None], g.col * (1 - warm[..., None] * 0.5) + hexc('#ff6f91') * warm[..., None] * 0.35, g.col)
    g.rad = np.where(sky, g.rad * (1 + warm * 0.5), g.rad)
    # the sun, banded in its lower half
    SX, SY, R = 0.18, 0.40, 0.25
    dx, dy = g.u - SX, g.v - SY; d = np.hypot(dx, dy)
    inside = (d < R) & sky
    t = np.clip((g.v - (SY - R)) / (2 * R), 0, 1)
    row = np.round((g.v - (SY - R)) / SP).astype(int)
    gap = (t > 0.5) & (np.mod(row, np.where(t > 0.78, 2, 3)) == 0)          # retro stripes, closer together lower down
    I = 0.95 - 0.25 * sst(0.7, 1.0, d / R)
    g.put(inside & ~gap, RMIN + (RMAX - RMIN) * I, ramp([(0, '#fff4a3'), (0.35, '#ffd23f'), (0.7, '#ff8a3d'), (1, '#ff4f8b')], t))
    g.put(inside & gap, 0.0008, hexc('#3d2a6b'))
    halo = sky & ~inside & (d < R * 1.5)
    g.grow(np.where(halo, (1 - (d - R) / (R * 0.5)) * 0.45, 0), ramp([(0, '#ffd23f'), (1, '#ff5d8f')], t), hi=RMAX * 0.8)
    # hills
    for x0, y0, amp, f, ph, stops in [(-0.55, 0.62, 0.04, 1.6, 0.0, [(0, '#7ef2c4'), (1, '#1aa7a0')]),
                                      (0.75, 0.635, 0.03, 2.1, 1.7, [(0, '#b48cff'), (1, '#5a3fcf')]),
                                      (-0.15, 0.655, 0.012, 3.3, 0.6, [(0, '#5aa9ff'), (1, '#2f5bd6')])]:
        top = y0 + amp * np.sin(g.u * f * math.pi + ph) + 0.02 * np.sin(g.u * 9 + ph) - 0.07 * np.exp(-((g.u - x0) / 0.3) ** 2)
        hill = (g.v > top) & sky
        depth = np.clip((g.v - top) / 0.12, 0, 1)
        shade = 0.95 - 0.45 * depth + 0.12 * noise(g.u * 9 + x0, g.v * 9)
        g.put(hill, RMIN + (RMAX - RMIN) * np.clip(shade, 0.2, 1), ramp(stops, depth))
    # the sea: wavy dotted lines, a glittering path under the sun
    sea = ~sky
    k = (g.v - HZ) / (1 - HZ)
    wave = sst(0.35, 0.9, noise(g.u * (2.5 - 1.5 * k), g.v * 14, oct=2) + 0.25 * np.sin(np.round((g.v - HZ) / SP) * 2.1))   # horizontal ripple streaks
    path = np.exp(-((g.u - SX) / (R * (0.45 + 0.9 * k))) ** 2)
    I = sea * (0.18 + 0.35 * wave * (1 - k * 0.4) + path * wave * 0.75)
    col = ramp([(0, '#5a3fcf'), (0.45, '#ff5d8f'), (0.8, '#ffd23f'), (1, '#fff4a3')], np.clip(0.25 * wave + path * wave * 0.9, 0, 1))
    g.put(sea, RMIN + (RMAX - RMIN) * np.clip(I, 0, 1), col)
    def bg(u, v):
        t = np.clip(v / HZ, 0, 1)
        img = ramp([(0, '#120c2e'), (0.55, '#2b1250'), (1, '#5a1f52')], t)
        img = np.where((v > HZ)[..., None], ramp([(0, '#2a1046'), (1, '#0e0a22')], (v - HZ) / (1 - HZ)), img)
        img += hexc('#ff7a59') * (np.exp(-np.hypot(u - SX, v - SY) / 0.38) * 0.35)[..., None]
        return img
    c = Canvas(W, H, g, bg)
    c.dots(glow=0.65)
    for x, y, s, col in [(0.62, 0.14, 0.022, '#fff1c9'), (-0.60, 0.20, 0.018, '#ffffff'), (0.95, 0.30, 0.014, '#ffd1e3')]:
        c.sparkle(x, y, s, col)
    # little dotted birds
    for bx, by, s in [(0.55, 0.30, 0.016), (0.62, 0.27, 0.012), (0.67, 0.32, 0.010)]:
        c.stroke(c.seg(bx - s, by - s * 0.5, bx, by), 0.0011, '#fff1c9', 0.85)
        c.stroke(c.seg(bx, by, bx + s, by - s * 0.5), 0.0011, '#fff1c9', 0.85)
    c.hud('DOT/SUNRISE', 'horizon grid 16.5 mrad  ·  06:12 local', '● GOOD MORNING', '#ffd23f', dim='#a08cc0', ruler=False)
    c.finish(out)


def candy(W, H, out):
    """A sweet solar system: candy-coloured halftone planets, a dotted ring and twinkles."""
    g = Grid(W / H, '#262c55')
    g.confetti(0.012, ['#fff3b0', '#ffd1e3', '#d9fff3', '#dff1ff'], lo=0.25, hi=0.5)
    BX, BY, BR = 0.30, 0.47, 0.27
    # ring behind
    th = -16; A, B = 0.48, 0.10
    g.ellipse_path(BX, BY, A, B, th, '#ffd23f', width=1.1)
    g.sphere(BX, BY, BR, [(0, '#3a1640'), (0.35, '#c2296a'), (0.7, '#ff5d8f'), (0.92, '#ffb3cf'), (1, '#fff0f6')], rim='#7ab8ff', bands=0.12)
    # ring in front: redraw the near half
    mark = np.zeros(g.u.shape, np.float32)
    for (AA, BB, cc, wd) in [(A, B, '#ffd23f', 1.1)]:
        ca, sa = math.cos(math.radians(th)), math.sin(math.radians(th))
        m = np.zeros(g.u.shape, np.float32)
        for t in np.linspace(0, math.pi, 2500):
            ex, ey = AA * math.cos(t), BB * math.sin(t)
            px, py = BX + ex * ca + ey * sa, BY - ex * sa + ey * ca
            j, i = round((py - 0.5) / SP) + g.NV, round(px / SP) + g.NU
            m[j, i] = max(m[j, i], 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t)))
        g.put(m > 0, 0.0016 + 0.0028 * wd * m, hexc(cc) * (0.4 + 0.6 * m)[..., None])
    for x, y, R, stops, rim in [(-0.50, 0.30, 0.13, [(0, '#0d3b3a'), (0.4, '#17b897'), (0.75, '#4ee6b0'), (1, '#e6fff6')], '#ffd23f'),
                                (-0.14, 0.78, 0.075, [(0, '#3d2a00'), (0.45, '#e0a800'), (0.8, '#ffd93d'), (1, '#fffbe0')], '#ff5d8f'),
                                (0.76, 0.76, 0.10, [(0, '#0b2350'), (0.4, '#2f7bff'), (0.75, '#6fb6ff'), (1, '#eaf5ff')], '#ff8a3d'),
                                (-0.74, 0.66, 0.065, [(0, '#241147'), (0.4, '#7a4fe0'), (0.8, '#b28dff'), (1, '#f3ecff')], '#4ee6b0'),
                                (0.40, 0.88, 0.045, [(0, '#4a1030'), (0.4, '#e0479a'), (0.8, '#ff7ac6'), (1, '#ffe6f4')], '#ffd93d'),
                                (-0.30, 0.13, 0.035, [(0, '#4a2000'), (0.4, '#ff7a1a'), (0.8, '#ffa94d'), (1, '#fff0dc')], '#6fb6ff')]:
        g.sphere(x, y, R, stops, rim=rim, rim_k=0.6)
    # a moon orbiting the mint planet
    g.ellipse_path(-0.50, 0.30, 0.21, 0.05, 12, '#d9fff3', hide=(-0.50, 0.30, 0.13), width=0.6)
    c = Canvas(W, H, g, bg_glow('#11142e', [(BX, BY, 0.45, '#3b1a4d', 0.6), (-0.5, 0.3, 0.2, '#0f3b46', 0.5), (0.76, 0.76, 0.2, '#14285a', 0.5)]))
    c.dots(glow=0.6)
    for x, y, s, col in [(-0.66, 0.14, 0.03, '#fff3b0'), (0.58, 0.12, 0.022, '#ffffff'), (0.10, 0.62, 0.02, '#ffd1e3'), (-0.95, 0.45, 0.016, '#d9fff3'), (0.66, 0.56, 0.018, '#fff3b0')]:
        c.sparkle(x, y, s, col)
    # label the big one, like Dot Orbit
    LX, LY = BX + 0.30, BY - 0.33
    c.stroke(c.seg(BX + 0.17, BY - 0.21, LX, LY), 0.0006, '#e9edf3', 0.45)
    c.stroke(c.seg(LX, LY, LX + 0.2, LY), 0.0006, '#e9edf3', 0.45)
    c.hud('DOT/CANDY', 'sweet system 16.5 mrad  ·  frame 007', '● SUGAR RUSH', '#ff7ac6', dim='#8890b0', ruler=False)
    c.finish(out, extra_text=[((LX + 0.006, LY - 0.066), 'BUBBLEGUM b', 40, True, '#ffe6f4'),
                              ((LX + 0.006, LY - 0.034), 'rings 1  ·  mood great', 28, False, '#8890b0')])


def rainbow(W, H, out):
    """Daytime: a dotted rainbow, puffy dotted clouds and a sun, on sky blue."""
    g = Grid(W / H, '#a8dcff', base_rad=0.0021)
    CX, CY = -0.05, 1.04
    r = np.hypot(g.u - CX, g.v - CY)
    cols = ['#ff4d6d', '#ff9f1c', '#ffd23f', '#3ddc84', '#2f9bff', '#8b5cf6']
    R0, BW = 0.40, 0.036
    for k, c in enumerate(cols):
        band = (r > R0 + k * BW) & (r < R0 + (k + 1) * BW)
        n = noise(g.u * 6 + k, g.v * 6)
        g.put(band, RMAX * (0.72 + 0.28 * n), hexc(c) * (0.92 + 0.15 * n)[..., None])
    # sun with dotted rays
    SX, SY, SR = 0.62, 0.22, 0.07
    d = np.hypot(g.u - SX, g.v - SY); a = np.arctan2(g.v - SY, g.u - SX)
    ray = (np.cos(a * 10) > 0.45) & (d > SR * 1.3) & (d < SR * 1.95)
    g.put(ray, RMAX * (0.8 - 0.45 * (d - SR * 1.3) / (SR * 0.65)), hexc("#ffb020"))
    g.put(d < SR, RMAX * (0.95 - 0.2 * (d / SR) ** 2), ramp([(0, '#fff7c2'), (1, '#ffc93c')], d / SR))
    # clouds: unions of balls, white on top, lilac-grey underneath
    def cloud(x, y, s):
        puffs = [(-1.0, 0.25, 0.55), (-0.45, -0.1, 0.75), (0.2, -0.25, 0.9), (0.85, 0.05, 0.7), (1.35, 0.3, 0.45), (0.2, 0.3, 0.7)]
        best = np.full(g.u.shape, 9.0, np.float32); shade = np.zeros(g.u.shape, np.float32)
        for px_, py_, pr in puffs:
            dx, dy = (g.u - (x + px_ * s)) / (pr * s), (g.v - (y + py_ * s)) / (pr * s)
            dd = np.hypot(dx, dy)
            closer = dd < best
            best = np.where(closer, dd, best); shade = np.where(closer, np.clip(0.55 - 0.45 * dy - 0.15 * dx, 0, 1), shade)
        flat = g.v < y + 0.42 * s                                        # flat cloud base
        inside = (best < 1) & flat
        g.put(inside, RMAX * (0.6 + 0.38 * shade), ramp([(0, '#9fb3e6'), (0.5, '#e3ecff'), (1, '#ffffff')], shade))
        g.rad = np.where((best >= 1) & (best < 1.2) & flat, g.rad * 0.5, g.rad)
    cloud(-0.62, 0.90, 0.09); cloud(0.50, 0.91, 0.085); cloud(-0.70, 0.30, 0.06); cloud(0.12, 0.16, 0.045); cloud(0.92, 0.56, 0.045); cloud(-1.05, 0.62, 0.05)
    g.confetti(0.006, ['#ffffff'], area=g.v < 0.5, lo=0.3, hi=0.5)
    def bg(u, v):
        img = ramp([(0, '#5ab8ff'), (0.7, '#8fd0ff'), (1, '#c4e8ff')], v)
        img += hexc('#fff2b3') * (np.exp(-np.hypot(u - SX, v - SY) / 0.3) * 0.35)[..., None]
        return img
    c = Canvas(W, H, g, bg)
    c.dots(glow=0.25, glow_r=0.004)
    for x, y, s, col in [(-0.30, 0.12, 0.026, '#ffffff'), (0.50, 0.40, 0.02, '#ffffff'), (-0.95, 0.55, 0.018, '#fff7c2')]:
        c.sparkle(x, y, s, col)
    c.hud('DOT/RAINBOW', 'sky grid 16.5 mrad  ·  chance of joy 100%', '● SUNNY SPELLS', '#e8365a', ink='#18305a', dim='#2f5a8f', ruler=False)
    c.finish(out, vignette=0.12, grain=0.004)


def ribbons(W, H, out):
    """Dot Orbit's wave ribbons, turned into a rainbow of flowing bands."""
    g = Grid(W / H, '#2a2c48')
    bands = [(0.22, 0.06, 1.3, 0.2, 0.034, ['#ff4d6d', '#ff8fa3']), (0.34, 0.07, 1.6, 1.4, 0.03, ['#ff9f1c', '#ffd08a']),
             (0.46, 0.08, 1.2, 2.7, 0.036, ['#ffd23f', '#fff3b0']), (0.58, 0.07, 1.8, 3.9, 0.03, ['#3ddc84', '#b9f6d2']),
             (0.70, 0.06, 1.4, 5.1, 0.034, ['#2f9bff', '#b3dbff']), (0.82, 0.05, 2.0, 0.9, 0.028, ['#8b5cf6', '#d6c4ff'])]
    for k, (y0, amp, f, ph, w, (c0, c1)) in enumerate(bands):
        yc = y0 + amp * np.sin(g.u * f * math.pi + ph) + 0.02 * np.sin(g.u * 5.1 + k * 1.7) + 0.08 * np.sin(g.u * 0.9 + k)
        I = np.exp(-((g.v - yc) / w) ** 2) * (0.35 + 0.65 * sst(-0.4, 0.9, np.sin(g.u * 2.1 + ph * 1.3)))
        hi = np.clip(1 - np.abs(g.v - yc) / w, 0, 1) ** 2                      # brighter core
        g.grow(I, ramp([(0, '#1b1d33'), (0.5, c0), (1, c1)], 0.35 + 0.4 * I + 0.25 * hi))
    # spray of dots thrown off the crests
    spray = g.rng.random(g.u.shape)
    pal = np.stack([hexc(b[5][0]) for b in bands])
    which = np.clip(((g.v - 0.16) / 0.12).astype(int), 0, 5)
    g.put((spray < 0.02) & (g.rad < 0.0024), RMAX * (0.35 + 0.4 * g.rng.random(g.u.shape)), pal[which])
    c = Canvas(W, H, g, bg_glow('#0f1022', [(-0.4, 0.4, 0.5, '#3a1838', 0.45), (0.6, 0.65, 0.5, '#102a48', 0.5)]))
    c.dots(glow=0.6)
    c.hud('DOT/RIBBONS', 'spectrum grid 16.5 mrad  ·  6 bands', '● ALL COLOURS', '#3ddc84', dim='#8a8ea8')
    c.finish(out)


def swirl(W, H, out):
    """A rainbow spiral galaxy of dots."""
    g = Grid(W / H, '#2a2342')
    CX, CY = 0.18, 0.50
    dx, dy = (g.u - CX), (g.v - CY) * 1.25
    r = np.hypot(dx, dy); th = np.arctan2(dy, dx)
    phase = th - np.log(r + 0.02) * 3.2
    arm = (0.5 + 0.5 * np.cos(2 * phase)) ** 2
    n = noise(g.u * 10, g.v * 10)
    I = (arm * (0.55 + 0.6 * n) * np.exp(-r / 0.38) * 1.9 + 0.12 * np.exp(-r / 0.3) + np.exp(-r / 0.07) * 1.3) * sst(0.75, 0.3, r)
    hue = np.clip(r / 0.55 + 0.06 * np.sin(phase * 2), 0, 1)
    col = ramp([(0, '#fff6d6'), (0.12, '#ffd23f'), (0.3, '#ff8a3d'), (0.45, '#ff4d8d'), (0.62, '#b25cff'), (0.8, '#3a8bff'), (1, '#3ddcc4')], hue)
    col = col * (0.7 + 0.45 * np.clip(I, 0, 1))[..., None]
    g.grow(np.clip(I, 0, 1), col)
    # outer stars and little satellite galaxies
    g.confetti(0.015, ['#ffffff', '#ffd1e3', '#d9fff3', '#fff3b0'], area=r > 0.5, lo=0.25, hi=0.55)
    for x, y, s, c0 in [(-0.62, 0.24, 0.07, '#3ddcc4'), (-0.75, 0.76, 0.05, '#ff8a3d'), (0.85, 0.20, 0.045, '#b25cff')]:
        d = np.hypot(g.u - x, (g.v - y) * 1.6)
        g.grow(np.clip(np.exp(-d / s) * 1.3 * (0.6 + 0.5 * n), 0, 1), ramp([(0, c0), (1, '#ffffff')], np.exp(-d / s)), hi=RMAX * 0.8)
    c = Canvas(W, H, g, bg_glow('#0c0a1a', [(CX, CY, 0.4, '#3a1a4a', 0.6), (CX, CY, 0.08, '#ffb36b', 0.25)]))
    c.dots(glow=0.7)
    for x, y, s, col in [(-0.30, 0.12, 0.024, '#fff3b0'), (0.62, 0.86, 0.02, '#ffffff'), (-0.92, 0.45, 0.016, '#ffd1e3'), (0.98, 0.58, 0.018, '#d9fff3')]:
        c.sparkle(x, y, s, col)
    c.hud('DOT/SWIRL', 'spiral grid 16.5 mrad  ·  2 arms', '● SPINNING', '#b25cff', dim='#8a84a8')
    c.finish(out)


SCENES = {'bloom': bloom, 'sunrise': sunrise, 'candy': candy, 'rainbow': rainbow, 'ribbons': ribbons, 'swirl': swirl}

if __name__ == '__main__':
    o = sys.argv[1]; os.makedirs(o, exist_ok=True)
    names = sys.argv[2:] or list(SCENES)
    size = os.environ.get('DOT_POP_SIZE')                      # e.g. 1280x720 for quick previews
    for n in names:
        if size:
            w, h = map(int, size.split('x')); SCENES[n](w, h, f'{o}/dot-{n}.jpg')
        else:
            SCENES[n](3840, 2160, f'{o}/dot-{n}-4k.jpg')
            SCENES[n](3440, 1440, f'{o}/dot-{n}-ultrawide.jpg')
        print('ok', n)
