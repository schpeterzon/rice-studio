"""'Dot Orbit' - a detailed dot-grid wallpaper. Every element snaps to one dot grid.
Coordinates: u centred (0 = middle), v 0..1 top to bottom, both in screen heights."""
import sys, os, math, numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates

def hexc(h):
    h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], np.float32) / 255
BG, DOT, LIT, ORANGE, COOL = hexc('#0f1115'), hexc('#2a2f38'), hexc('#e9edf3'), hexc('#ff6b4a'), hexc('#6f8cff')

_g = np.random.default_rng(1).random((128, 128)).astype(np.float32)
def noise(x, y, f=1.0):
    s = 0; a = 1; n = 0
    for o in range(4):
        s = s + a * map_coordinates(_g, [np.mod(y * f * 2**o + o * 7.1, 128), np.mod(x * f * 2**o - o * 3.3, 128)], order=3, mode='grid-wrap')
        n += a; a *= .5
    return s / n

def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def render(W, H, out):
    u = ((np.arange(W, dtype=np.float32) - W / 2 + .5) / H)[None, :].repeat(H, 0)
    v = ((np.arange(H, dtype=np.float32) + .5) / H)[:, None].repeat(W, 1)
    px = 1 / H
    sp = 0.0165                                   # grid spacing
    cu = np.round(u / sp) * sp                    # nearest dot centre
    cv = 0.5 + np.round((v - 0.5) / sp) * sp
    dist = np.sqrt((u - cu) ** 2 + (v - cv) ** 2)
    rmax = sp * 0.43

    # background: deep navy bloom behind the sphere, vignette
    SX, SY, R = 0.30, 0.46, 0.30
    rr = np.sqrt((u - SX) ** 2 + (v - SY) ** 2)
    img = BG + hexc('#16203a') * (np.exp(-rr / 0.45) * 0.55)[..., None]

    rad = np.full_like(u, 0.0019); col = np.broadcast_to(DOT, u.shape + (3,)).copy()
    # faint large-scale texture in the base grid
    tex = noise(cu * 3, cv * 3)
    rad *= 0.75 + 0.6 * tex
    col *= (0.75 + 0.5 * tex)[..., None]

    # ---- halftone sphere ------------------------------------------------
    dx, dy = (cu - SX) / R, (cv - SY) / R
    d2 = dx * dx + dy * dy; inside = d2 < 1
    z = np.sqrt(np.clip(1 - d2, 0, 1))
    L = np.array([-0.62, -0.58, 0.30]); L /= np.linalg.norm(L)
    lam = np.clip(dx * L[0] + dy * L[1] + z * L[2], 0, 1)
    bands = 0.5 + 0.5 * np.sin((dy * 9 + 1.6 * noise(dx * 2 + 4, dy * 6)) * math.pi)
    lam = np.clip(lam * (0.9 + 0.15 * bands), 0, 1) ** 1.35
    rim = (1 - z) ** 2.5 * np.clip(dx * 0.7 + dy * 0.55, 0, 1)
    s_rad = 0.0012 + (rmax - 0.0012) * lam ** 0.9
    s_col = DOT * (1 - lam[..., None]) + LIT * lam[..., None] ** 1.2
    drim = (1 - z) ** 1.6 * np.clip(-(dx * L[0] + dy * L[1]) * 1.2, 0, 1) * 0.55
    s_rad = np.maximum(s_rad, 0.0017 + drim * rmax * 0.5)
    s_col = s_col + COOL * drim[..., None] * 0.9 + DOT * 0.25
    rad = np.where(inside, s_rad, rad); col = np.where(inside[..., None], s_col, col)
    # contact shadow ring just outside the limb
    ring = (d2 >= 1) & (d2 < 1.22)
    rad = np.where(ring, rad * 0.45, rad)

    # ---- dotted wave ribbon along the bottom ------------------------------
    for k, (y0, amp, f, ph, w, tint) in enumerate([(0.77, 0.055, 2.1, 0.4, 0.030, LIT), (0.83, 0.04, 3.0, 2.2, 0.022, COOL)]):
        yc = y0 + amp * np.sin(cu * f * math.pi + ph) + 0.015 * np.sin(cu * 7.3 + k)
        I = np.exp(-((cv - yc) / w) ** 2) * (0.45 + 0.55 * sst(-0.2, 0.8, np.sin(cu * 2.4 + ph)))
        I = I * (1 - inside)
        w_rad = 0.0012 + (rmax * 0.8) * I
        grow = w_rad > rad
        rad = np.where(grow, w_rad, rad)
        col = np.where(grow[..., None], DOT * (1 - I[..., None]) + tint * I[..., None] * 0.85, col)

    # ---- orbit: tilted ellipse of orange dots -----------------------------
    th = math.radians(-14); ca, sa = math.cos(th), math.sin(th)
    A, B = 0.50, 0.12
    # sample the ellipse and mark the grid cells it passes through
    iu = np.round(u / sp).astype(np.int32); iv = np.round((v - 0.5) / sp).astype(np.int32)
    NU, NV = int(W / H / sp) + 8, int(1 / sp) + 8
    mark = np.zeros((2 * NV + 1, 2 * NU + 1), np.float32)
    for t in np.linspace(0, 2 * math.pi, 4000, endpoint=False):
        ex, ey = A * math.cos(t), B * math.sin(t)
        x, y = SX + ex * ca + ey * sa, SY - ex * sa + ey * ca
        if ey < 0 and (x - SX) ** 2 + (y - SY) ** 2 < R * R:
            continue                                  # far side hidden by the sphere
        gi, gj = round(x / sp), round((y - 0.5) / sp)
        mark[gj + NV, gi + NU] = max(mark[gj + NV, gi + NU], 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t)))
    fade = mark[np.clip(iv + NV, 0, 2 * NV), np.clip(iu + NU, 0, 2 * NU)]
    on = fade > 0
    rad = np.where(on, 0.0016 + 0.0026 * fade, rad)
    col = np.where(on[..., None], ORANGE * (0.35 + 0.65 * fade)[..., None], col)

    # draw all dots (anti-aliased)
    a = np.clip(0.5 - (dist - rad) / px, 0, 1)[..., None]
    img = img * (1 - a) + col * a

    # glow from bright dots
    glow = gaussian_filter(img - BG, (H * 0.006, H * 0.006, 0))
    img = img + np.clip(glow, 0, None) * 0.55

    # ---- vector details (not grid-snapped) --------------------------------
    def seg_sdf(x1, y1, x2, y2):
        pxv, pyv = u - x1, v - y1; bx, by = x2 - x1, y2 - y1
        h = np.clip((pxv * bx + pyv * by) / (bx * bx + by * by), 0, 1)
        return np.sqrt((pxv - bx * h) ** 2 + (pyv - by * h) ** 2)
    def stroke(sdf, w, c, alpha):
        aa = np.clip(0.5 - (sdf - w) / px, 0, 1)[..., None] * alpha
        return img * (1 - aa) + c * aa
    snap = lambda x, y: (round(x / sp) * sp, 0.5 + round((y - 0.5) / sp) * sp)

    # focal planet on the orbit, near side
    t = math.radians(62)
    fx0, fy0 = A * math.cos(t), B * math.sin(t)
    FX, FY = SX + fx0 * ca + fy0 * sa, SY - fx0 * sa + fy0 * ca
    FX, FY = snap(FX, FY)
    fd = np.sqrt((u - FX) ** 2 + (v - FY) ** 2)
    img += ORANGE * (np.exp(-fd / 0.025) * 0.35)[..., None]
    img = stroke(fd - 0.0085, 0, ORANGE, 1.0)
    img = stroke(np.abs(fd - 0.022), 0.0007, ORANGE, 0.55)
    img = stroke(np.abs(fd - 0.034), 0.0005, ORANGE, 0.22)
    # leader line to label
    LX, LY = FX + 0.07, FY - 0.17
    img = stroke(seg_sdf(FX + 0.016, FY - 0.024, LX, LY), 0.0006, LIT, 0.45)
    img = stroke(seg_sdf(LX, LY, LX + 0.21, LY), 0.0006, LIT, 0.45)

    # constellation in the upper left, on grid dots
    rng = np.random.default_rng(7)
    stars = [snap(x, y) for x, y in [(-0.72, 0.16), (-0.60, 0.11), (-0.49, 0.19), (-0.42, 0.13), (-0.33, 0.22), (-0.55, 0.28), (-0.47, 0.34)]]
    links = [(0, 1), (1, 2), (2, 3), (3, 4), (2, 5), (5, 6)]
    for i, j in links:
        img = stroke(seg_sdf(*stars[i], *stars[j]), 0.0005, LIT, 0.28)
    for k, (x, y) in enumerate(stars):
        r = 0.0042 if k in (2, 5) else 0.003
        sd = np.sqrt((u - x) ** 2 + (v - y) ** 2)
        img += LIT * (np.exp(-sd / 0.008) * 0.25)[..., None]
        img = stroke(sd - r, 0, ORANGE if k == 2 else LIT, 1.0)

    # corner crosshairs on grid points
    a_w = W / H / 2
    for cx_, cy_ in [(-a_w + 0.06, 0.06), (a_w - 0.06, 0.06), (-a_w + 0.06, 0.94), (a_w - 0.06, 0.94)]:
        cx_, cy_ = snap(cx_, cy_)
        img = stroke(seg_sdf(cx_ - 0.012, cy_, cx_ + 0.012, cy_), 0.0005, LIT, 0.5)
        img = stroke(seg_sdf(cx_, cy_ - 0.012, cx_, cy_ + 0.012), 0.0005, LIT, 0.5)
    # scale ruler bottom-left
    rx, ry = snap(-a_w + 0.11, 0.93)
    img = stroke(seg_sdf(rx, ry, rx + sp * 10, ry), 0.0005, LIT, 0.45)
    for i in range(11):
        hgt = 0.008 if i % 5 == 0 else 0.004
        img = stroke(seg_sdf(rx + sp * i, ry, rx + sp * i, ry - hgt), 0.0005, LIT, 0.45)

    # grain + vignette
    vig = 1 - 0.28 * ((u / (W / H)) ** 2 * 1.6 + (v - 0.5) ** 2 * 1.2)
    img = img * vig[..., None] + np.random.default_rng(3).normal(0, 0.006, (H, W))[..., None]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))

    # ---- text labels ------------------------------------------------------
    dr = ImageDraw.Draw(im)
    fp = '/usr/share/fonts/fira-code/FiraCode-Regular.ttf'; fb = '/usr/share/fonts/fira-code/FiraCode-Bold.ttf'
    S = H / 2160
    F = lambda s, b=False: ImageFont.truetype(fb if b else fp, int(s * S))
    toPx = lambda x, y: (int(W / 2 + x * H), int(y * H))
    soft, dim, org = (233, 237, 243, 255), (120, 128, 140, 255), (255, 107, 74, 255)
    x0, y0 = toPx(LX + 0.006, LY - 0.066)
    dr.text((x0, y0), 'KEPLER-186 f', font=F(40, True), fill=soft)
    x0, y0 = toPx(LX + 0.006, LY - 0.034)
    dr.text((x0, y0), 'orbit 129.9 d  ·  radius 1.17 Earth', font=F(28), fill=dim)
    tlx, tly = toPx(-a_w + 0.085, 0.045)
    dr.text((tlx, tly), 'DOT/ORBIT', font=F(34, True), fill=soft)
    dr.text((tlx, tly + int(46 * S)), 'survey grid 16.5 mrad  ·  frame 004', font=F(26), fill=dim)
    brx, bry = toPx(a_w - 0.085, 0.925)
    t1 = 'RA 19h 54m 36s   DEC +43° 57\' 18"'
    w1 = dr.textlength(t1, font=F(26))
    dr.text((brx - w1, bry), t1, font=F(26), fill=dim)
    t2 = '● TRACKING'
    w2 = dr.textlength(t2, font=F(26, True))
    dr.text((brx - w2, bry - int(42 * S)), t2, font=F(26, True), fill=org)
    sx_, sy_ = toPx(rx, ry + 0.008)
    dr.text((sx_, sy_), '0      5      10 AU', font=F(22), fill=dim)
    im.save(out, quality=95, subsampling=0) if out.endswith('.jpg') else im.save(out, optimize=True)

if __name__ == '__main__':
    o = sys.argv[1]; os.makedirs(o, exist_ok=True)
    render(3840, 2160, f'{o}/dot-orbit-4k.png')
    render(3440, 1440, f'{o}/dot-orbit-ultrawide.png')
    print('ok')
