"""Minimalist flat wallpapers rendered with anti-aliased signed distance fields.
Coordinates: u centred (0 = middle), v 0..1 top to bottom, both in screen heights."""
import sys, os, json, numpy as np
from PIL import Image

def hexc(h):
    h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], np.float32) / 255

class Canvas:
    def __init__(s, W, H, bg):
        s.W, s.H = W, H
        u = (np.arange(W, dtype=np.float32) - W / 2 + .5) / H
        v = (np.arange(H, dtype=np.float32) + .5) / H
        s.u, s.v = np.meshgrid(u, v)
        s.img = np.ones((H, W, 3), np.float32) * hexc(bg)
    def fill(s, sdf, col, alpha=1.0):
        a = np.clip(0.5 - sdf * s.H, 0, 1)[..., None] * alpha
        s.img = s.img * (1 - a) + hexc(col) * a
    def circle(s, cx, cy, r):
        return np.sqrt((s.u - cx) ** 2 + (s.v - cy) ** 2) - r
    def save(s, path):
        Image.fromarray((np.clip(s.img, 0, 1) * 255 + .5).astype(np.uint8)).save(path, optimize=True)

def inter(a, b): return np.maximum(a, b)
def sub(a, b): return np.maximum(a, -b)
def union(a, b): return np.minimum(a, b)

W = {}
def wall(name, colors):
    def deco(f): W[name] = (f, colors); return f
    return deco

@wall('horizon', ['#1d2d44', '#0d1321', '#f0a868'])
def horizon(c):
    hz = 0.66
    c.fill(hz - c.v, '#0d1321')
    c.fill(inter(c.circle(0, hz, 0.13), c.v - hz), '#f0a868')
    for i, (w, y) in enumerate([(0.20, .70), (0.14, .735), (0.09, .77), (0.05, .805)]):
        c.fill(inter(np.abs(c.u) - w / 2, np.abs(c.v - y) - 0.0045), '#f0a868', 0.9 - i * 0.15)

@wall('retro-sun', ['#1a1423', '#ff7b54', '#ffb26b'])
def retro(c):
    cy, r = 0.52, 0.26
    d = c.circle(0, cy, r)
    gaps = None
    for i in range(6):
        y = cy + 0.03 + i * 0.038; th = 0.003 + i * 0.0026
        g = np.abs(c.v - y) - th
        gaps = g if gaps is None else union(gaps, g)
    sun = sub(d, gaps)
    c.fill(inter(sun, cy - c.v), '#ffb26b')
    c.fill(inter(sun, c.v - cy), '#ff7b54')
    c.fill(np.abs(c.v - (cy + r + 0.04)) - 0.0018, '#ff7b54', 0.6)

@wall('two-circles', ['#e9e6df', '#2b4c7e', '#e07a5f', '#3d405b'])
def circles(c):
    a = c.circle(-0.10, 0.48, 0.20); b = c.circle(0.12, 0.52, 0.20)
    c.fill(a, '#2b4c7e'); c.fill(b, '#e07a5f'); c.fill(inter(a, b), '#3d405b')

@wall('peak', ['#9db4c0', '#253237', '#e0fbfc', '#f4a259'])
def peak(c):
    px, py, k = 0.0, 0.30, 1.05
    mtn = (py + np.abs(c.u - px) * k - c.v) / np.sqrt(1 + k * k)
    mtn2 = (0.52 + np.abs(c.u - 0.55) * 0.8 - c.v) / np.sqrt(1.64)
    mtn3 = (0.56 + np.abs(c.u + 0.6) * 0.75 - c.v) / np.sqrt(1.5625)
    c.fill(c.circle(0.34, 0.24, 0.045), '#f4a259')
    c.fill(union(mtn2, mtn3), '#5c6b73')
    c.fill(mtn, '#253237')
    zig = 0.43 + 0.018 * np.abs(((c.u * 22) % 2) - 1)
    c.fill(inter(mtn, c.v - zig), '#e0fbfc')  # snow: inside the peak, above the zigzag
    c.fill(0.86 - c.v, '#253237')

@wall('dot-grid', ['#0f1115', '#262b33', '#ff6b4a'])
def dots(c):
    sp = 0.045
    gu = (np.mod(c.u + sp / 2, sp) - sp / 2); gv = (np.mod(c.v - 0.5 + sp / 2, sp) - sp / 2)
    c.fill(np.sqrt(gu ** 2 + gv ** 2) - 0.0040, '#2c323c')
    c.fill(c.circle(sp * 3, 0.5 - sp * 2, 0.0115), '#ff6b4a')

@wall('arc', ['#2d3142', '#bfc0c0', '#ef8354'])
def arc(c):
    ring = np.abs(c.circle(0, 0.62, 0.34)) - 0.004
    c.fill(inter(ring, c.v - 0.80), '#bfc0c0')
    c.fill(c.circle(0.24, 0.62 - 0.24, 0.05), '#ef8354')
    c.fill(np.abs(c.v - 0.80) - 0.0018, '#4f5d75')

@wall('waves', ['#264653', '#2a9d8f', '#e9c46a', '#f4a261'])
def waves(c):
    for i, (y, amp, f, col) in enumerate([(0.62, .025, 3.2, '#2a9d8f'), (0.72, .022, 4.0, '#e9c46a'), (0.82, .02, 5.1, '#f4a261')]):
        c.fill(y + amp * np.sin(c.u * f * np.pi + i * 1.3) - c.v, col)

@wall('split', ['#3d5a80', '#98c1d9', '#ee6c4d'])
def split(c):
    edge = c.u - (0.08 + 0.10 * np.sin(c.v * 2.4))
    c.fill(-edge, '#3d5a80'); c.fill(edge, '#98c1d9')
    c.fill(c.circle(0.08 + 0.10 * np.sin(0.62 * 2.4), 0.62, 0.06), '#ee6c4d')

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    meta = {}
    for name, (f, cols) in W.items():
        for tag, (w, h) in {'4k': (3840, 2160), 'ultrawide': (3440, 1440)}.items():
            cv = Canvas(w, h, cols[0]); f(cv); cv.save(f'{out}/{name}-{tag}.png')
        meta[name] = cols
    json.dump(meta, open(f'{out}/palettes.json', 'w'), indent=1)
    print('ok', len(W))
