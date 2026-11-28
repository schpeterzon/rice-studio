"""Generative wallpapers. Coordinates are normalised to screen height and centred,
so a 21:9 render shows the same centre as 16:9 plus more on the sides."""
import sys, os, numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter
from PIL import Image

G = {}
def grid(seed):
    if seed not in G:
        G[seed] = np.random.default_rng(seed).random((256, 256)).astype(np.float32)
    return G[seed]

def vnoise(x, y, seed=0):
    return map_coordinates(grid(seed), [np.mod(y, 256), np.mod(x, 256)], order=3, mode='grid-wrap').astype(np.float32)

def fbm(x, y, octaves=6, seed=0, lac=2.0, gain=0.5):
    s, a, f, norm = 0, 1.0, 1.0, 0
    for o in range(octaves):
        s = s + a * vnoise(x * f + 17.3 * o, y * f - 9.1 * o, seed + o)
        norm += a; a *= gain; f *= lac
    return s / norm

def hexc(h):
    h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) / 255 for i in (0, 2, 4)], np.float32)

def ramp(t, stops):
    """t array 0..1 -> RGB using list of (pos, hex)."""
    t = np.clip(t, 0, 1); out = np.zeros(t.shape + (3,), np.float32)
    ps = [p for p, _ in stops]; cs = [hexc(c) for _, c in stops]
    for c in range(3):
        out[..., c] = np.interp(t, ps, [col[c] for col in cs])
    return out

def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def coords(W, H):
    u = (np.arange(W, dtype=np.float32) - W / 2) / H
    v = np.arange(H, dtype=np.float32) / H
    return np.meshgrid(u, v)

def stars(W, H, density, seed, sigma=0.7, vmax=1.0):
    rng = np.random.default_rng(seed)
    n = int(density * W * H / 1e4)
    img = np.zeros((H, W), np.float32)
    xs = rng.integers(0, W, n); ys = rng.integers(0, int(H * vmax), n)
    img[ys, xs] = rng.pareto(2.2, n).astype(np.float32) * 0.6 + 0.1
    s = H / 2160
    return np.clip(gaussian_filter(img, sigma * s * 1.6) * (6 * s * s + 2), 0, 3)

def finish(rgb, seed=1, grain=0.012, vignette=0.25):
    H, W = rgb.shape[:2]
    u, v = coords(W, H)
    vig = 1 - vignette * (u ** 2 * 0.5 + (v - 0.5) ** 2 * 1.4)
    rgb = rgb * vig[..., None]
    rgb = rgb + np.random.default_rng(seed).normal(0, grain, rgb.shape[:2])[..., None].astype(np.float32)
    rgb = np.clip(rgb, 0, 1) ** (1 / 1.0)
    return (rgb * 255 + 0.5).astype(np.uint8)

# ------------------------------------------------------------------ 1 Aurora
def aurora(W, H):
    u, v = coords(W, H); hz = 0.70
    sky = ramp(v / hz, [(0, '#010208'), (0.6, '#050a1c'), (1, '#0f1d3a')])
    st = stars(W, H, 9, 3, vmax=hz)
    sky += st[..., None] * hexc('#dfe6ff') * 0.9
    for k, (base, amp, cols, gain, seed) in enumerate([
            (0.36, 0.13, [(0, '#3dffb0'), (0.35, '#1fd6a8'), (0.75, '#6a4cff'), (1, '#c04cff')], 1.0, 10),
            (0.30, 0.08, [(0, '#5dffcf'), (0.5, '#3a7bff'), (1, '#ff4fd8')], 0.45, 20)]):
        u1 = u[0]
        c = base + amp * (fbm(u1 * 1.8, np.full_like(u1, 3.3 + k), 4, seed) - 0.5) * 2.4
        d = v - c[None, :]
        prof = np.where(d < 0, np.exp(d / 0.22), np.exp(-d / 0.010))
        warp = fbm(u * 2, v * 0.2, 3, seed + 5)
        rays = fbm((u + 0.15 * warp) * 55, v * 0.35, 3, seed + 7)
        rays = 0.45 + 1.1 * rays ** 2
        band = 0.25 + 0.75 * sstep(0.3, 0.6, fbm(u1 * 0.7, np.full_like(u1, 8.1 + k), 3, seed + 9))[None, :]
        I = prof * rays * band * gain
        col = ramp(np.clip(-d / 0.28, 0, 1), cols)
        sky += col * I[..., None] * 0.95
    sky = np.clip(sky, 0, None)
    sky = sky + gaussian_filter(sky, (H * 0.02, H * 0.02, 0)) * 0.35
    # mountains
    u1 = u[0]
    r = fbm(u1 * 2.2, np.full_like(u1, 1.7), 6, 33)
    ridge = 1 - np.abs(2 * fbm(u1 * 1.1, np.full_like(u1, 5.5), 5, 44) - 1)
    mt = hz - 0.03 - 0.16 * ridge ** 2.2 - 0.05 * r
    mt2 = hz - 0.01 - 0.07 * fbm(u1 * 3.5, np.full_like(u1, 9.9), 6, 55)
    img = sky.copy()
    far = v > mt2[None, :] - 0.03
    img = np.where((v > mt[None, :])[..., None], img * 0.0 + hexc('#04060d'), img)
    img = np.where((v > mt2[None, :])[..., None], hexc('#010205'), img)
    # lake: mirror with ripples
    hr = int(hz * H)
    rows = np.arange(hr, H)
    src = np.clip(2 * hr - rows, 0, hr - 1)
    out = img.copy()
    rng = np.random.default_rng(5)
    jit = (np.sin(rows * 0.9) * 2 + rng.normal(0, 1.5, len(rows))) * (rows - hr) / (H - hr) * 6 * H / 2160
    for i, (y, sy) in enumerate(zip(rows, src)):
        out[y] = np.roll(img[sy], int(jit[i]), axis=0) * (0.62 - 0.25 * (y - hr) / (H - hr))
    out[hr:] += hexc('#0b1430') * 0.25
    return finish(out, 1, 0.010, 0.2)

# ------------------------------------------------------------------ 2 Dunes
def dunes(W, H):
    u, v = coords(W, H)
    sky = ramp(v / 0.62, [(0, '#1d1640'), (0.45, '#5a2a6b'), (0.75, '#c8587a'), (0.92, '#ff9a72'), (1, '#ffd29a')])
    sx, sy = 0.22, 0.47
    r = np.sqrt((u - sx) ** 2 + (v - sy) ** 2)
    sky += hexc('#ffcf8f') * (np.exp(-r / 0.18) * 0.55)[..., None]
    sky = np.where((r < 0.055)[..., None], hexc('#fff1d6'), sky)
    sky += hexc('#ffb07a') * (np.exp(-np.abs(v - 0.585) / 0.03) * 0.25)[..., None]
    st = stars(W, H, 2.5, 9, vmax=0.3) * np.clip(1 - v / 0.3, 0, 1)
    sky += st[..., None] * 0.7
    img = sky
    layers = 6
    for k in range(layers):
        t = k / (layers - 1)
        base = 0.56 + 0.44 * t ** 1.25
        amp = 0.03 + 0.10 * t
        u1 = u[0]
        n = fbm(u1 * (2.2 - 1.2 * t) + k * 13, np.full_like(u1, k * 3.1), 5, 70 + k)
        crest = base - amp * (1 - np.abs(2 * n - 1)) ** 1.6
        # slope of crest -> faces toward the sun (sun is at u=sx, left/right)
        slope = np.gradient(crest) * W / H
        lit_side = np.where(u1 < sx, -slope, slope)
        lit = sstep(-0.05, 0.25, lit_side)
        d = v - crest[None, :]
        near = ramp(np.full(1, t), [(0, '#d98a8a'), (0.4, '#a8506a'), (0.75, '#5e2a54'), (1, '#2a1430')])[0]
        shadow = near * 0.55 + hexc('#20103a') * 0.15
        light = near * 1.0 + hexc('#ffb27a') * (0.35 - 0.25 * t)
        col = shadow[None, None, :] + (light - shadow)[None, None, :] * lit[None, :, None] * np.exp(-np.clip(d, 0, None) / (0.05 + 0.05 * t))[..., None]
        haze = (1 - t) ** 1.5 * 0.55
        col = col * (1 - haze) + hexc('#f29a86') * haze
        rim = np.exp(-np.abs(d) / 0.0016) * lit[None, :] * (0.6 - 0.4 * t)
        col = col + hexc('#ffd9a8') * rim[..., None]
        img = np.where((d > 0)[..., None], col, img)
    return finish(img, 2, 0.014, 0.25)

# ------------------------------------------------------------------ 3 Flow field
def flow(W, H):
    a = W / H
    rng = np.random.default_rng(4)
    N = int(26000 * a)
    px = rng.uniform(-a / 2 - 0.1, a / 2 + 0.1, N).astype(np.float32)
    py = rng.uniform(-0.1, 1.1, N).astype(np.float32)
    tint = fbm(px * 0.6, py * 0.6, 3, 91)
    cols = ramp(sstep(0.36, 0.64, tint), [(0, '#18e0ff'), (0.35, '#4a6bff'), (0.65, '#d23dff'), (1, '#ff8a3d')])
    acc = np.zeros((3, H * W), np.float32)
    step = 0.0010
    for s in range(260):
        ang = fbm(px * 1.3, py * 1.3, 3, 77) * np.pi * 4.0
        px += np.cos(ang) * step; py += np.sin(ang) * step
        ix = ((px + a / 2) * H).astype(np.int64); iy = (py * H).astype(np.int64)
        ok = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
        idx = iy[ok] * W + ix[ok]
        fade = np.sin(np.pi * s / 260)
        for c in range(3):
            acc[c] += np.bincount(idx, weights=cols[ok, c] * fade, minlength=H * W).astype(np.float32)
    acc = acc.reshape(3, H, W).transpose(1, 2, 0)
    acc = gaussian_filter(acc, (0.5 * H / 2160, 0.5 * H / 2160, 0))
    k = 2.2 * (2160 / H) ** 0  # density per pixel is resolution-independent enough
    img = 1 - np.exp(-acc * 0.55 * H / 2160)
    glow = gaussian_filter(img, (H * 0.012, H * 0.012, 0))
    bg = ramp(coords(W, H)[1], [(0, '#05050c'), (1, '#0b0716')])
    img = bg + img * 0.95 + glow * 0.8
    return finish(img, 3, 0.010, 0.35)

# ------------------------------------------------------------------ 4 Planet
def planet(W, H):
    u, v = coords(W, H)
    R = 1.7; cy = 0.80 + R
    r = np.sqrt(u ** 2 + (v - cy) ** 2); d = r - R
    neb = fbm(u * 1.4 + 3, v * 1.4, 6, 101)
    neb2 = fbm(u * 2.2 - 7, v * 2.2, 5, 111)
    space = ramp(v, [(0, '#03030a'), (1, '#060a18')])
    space += hexc('#5a2bb0') * (sstep(0.45, 0.8, neb) * 0.22)[..., None]
    space += hexc('#1f8fb0') * (sstep(0.5, 0.85, neb2) * 0.16)[..., None]
    space += stars(W, H, 10, 12)[..., None] * hexc('#e8ecff') * 0.9
    # atmosphere outside the limb, strongest near the sun at top centre
    ang = np.abs(u) / 1.2
    sunside = np.exp(-ang ** 2 / 0.35)
    atm = (np.exp(-np.clip(d, 0, None) / 0.012) * 0.9 + np.exp(-np.clip(d, 0, None) / 0.07) * 0.35) * (0.35 + 0.65 * sunside)
    img = space + (hexc('#4fc8ff')[None, None] * atm[..., None]) * (d > 0)[..., None]
    # planet body
    inside = d <= 0
    depth = np.clip(-d / 0.5, 0, 1)
    clouds = fbm(u * 6, (v - cy) * 18, 6, 121)
    body = ramp(depth, [(0, '#0b2a4a'), (0.15, '#06111f'), (1, '#020409')])
    body += hexc('#2a6c9a') * (sstep(0.55, 0.8, clouds) * np.exp(-(-d) / 0.08) * 0.35)[..., None]
    city = fbm(u * 260, v * 260, 2, 131)
    lights = (sstep(0.70, 0.74, city) * sstep(0.45, 0.65, fbm(u * 5, v * 5, 4, 141)) * sstep(0.02, 0.12, -d))
    body += hexc('#ffb560') * (lights * 0.35)[..., None]
    limb = np.exp(-np.abs(d) / 0.0025) * (0.25 + 0.75 * sunside)
    body += hexc('#bfeaff') * limb[..., None]
    img = np.where(inside[..., None], body, img)
    # rising sun just over the limb + anamorphic flare
    sx, sy = 0.0, 0.80 - 0.004
    rs = np.sqrt((u - sx) ** 2 + (v - sy) ** 2)
    sun = np.exp(-rs / 0.006) * 2.5 + np.exp(-rs / 0.05) * 0.5 + np.exp(-rs / 0.25) * 0.15
    streak = np.exp(-np.abs(v - sy) / 0.0025) * np.exp(-np.abs(u - sx) / 0.3) * 0.45
    img += (hexc('#fff4e0') * sun[..., None] + hexc('#9fd8ff') * streak[..., None]) * (~inside | (d > -0.01))[..., None]
    img = img / (1 + img * 0.25)
    return finish(img, 4, 0.010, 0.2)

# ------------------------------------------------------------------ 5 Liquid
def liquid(W, H):
    u, v = coords(W, H)
    x, y = u * 1.3, v * 1.3
    q1 = fbm(x, y, 5, 201); q2 = fbm(x + 5.2, y + 1.3, 5, 202)
    r1 = fbm(x + 4 * q1 + 1.7, y + 4 * q2 + 9.2, 5, 203); r2 = fbm(x + 4 * q1 + 8.3, y + 4 * q2 + 2.8, 5, 204)
    f = fbm(x + 4 * r1, y + 4 * r2, 5, 205)
    t = sstep(0.25, 0.75, f)
    col = ramp(t, [(0, '#060814'), (0.3, '#152a6b'), (0.55, '#6b2fa8'), (0.75, '#e0457b'), (0.9, '#ffb36b'), (1, '#fff0d0')])
    col = col * (0.6 + 0.6 * sstep(0.3, 0.8, q1))[..., None]
    col += hexc('#25e0d0') * (sstep(0.6, 0.85, r2) * 0.25 * (1 - t))[..., None]
    # sheen from gradient (fake specular)
    gy, gx = np.gradient(f * H / 300)
    spec = np.clip(-gx * 0.6 - gy * 0.8, 0, None) ** 2
    col += hexc('#ffffff') * np.clip(spec * 0.15, 0, 0.35)[..., None]
    return finish(col, 5, 0.016, 0.3)

# ------------------------------------------------------------------ 6 Topographic
def topo(W, H):
    u, v = coords(W, H)
    x, y = u * 1.6, v * 1.6
    w = fbm(x * 0.7, y * 0.7, 3, 301)
    h = fbm(x + 1.5 * w, y + 1.5 * w, 6, 302)
    h = (h - 0.25) / 0.5
    N = 26
    f = h * N
    gy, gx = np.gradient(f)
    gm = np.sqrt(gx ** 2 + gy ** 2) + 1e-6
    dist = np.abs(f - np.round(f)) / gm
    idx = np.round(f).astype(int)
    major = (idx % 5 == 0)
    s = H / 2160
    width = np.where(major, 3.0, 1.5) * s
    line = np.clip(1 - dist / width, 0, 1)
    hn = sstep(0.1, 0.95, h)
    col = ramp(hn, [(0, '#1d6f7a'), (0.4, '#3fa4a0'), (0.7, '#d7b56d'), (1, '#ff7a4d')])
    bg = ramp(hn, [(0, '#060b10'), (1, '#121820')])
    lit = line * np.where(major, 1.0, 0.6)
    glow = gaussian_filter(lit, H * 0.004)
    img = bg + col * lit[..., None] * 1.1 + col * glow[..., None] * 1.6
    peak = np.exp(-((h - h.max()) / 0.02) ** 2)
    img += hexc('#ff9a5a') * (peak * 0.15)[..., None]
    return finish(img, 6, 0.008, 0.3)

FUN = dict(aurora=aurora, dunes=dunes, flow=flow, planet=planet, liquid=liquid, topo=topo)
if __name__ == '__main__':
    name, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for tag, (W, H) in {'4k': (3840, 2160), 'ultrawide': (3440, 1440)}.items():
        img = FUN[name](W, H)
        Image.fromarray(img).save(f'{out}/{name}-{tag}.jpg', quality=95, subsampling=0)
    print('done', name)
