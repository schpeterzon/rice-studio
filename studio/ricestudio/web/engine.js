function AsciiEngine(cv, opt) {
// ---------- setup ----------
const ctx = cv.getContext('2d', { alpha: false });
const P = new Map([['size', opt.size]]);
let FS = +P.get('size') || 14, FS0 = FS;   // FS0: the chosen size; some scenes draw a bit finer
let W, H, cols, rows, cw, ch, AR, N, chars, lvl, order;
let now = 0, fitted = false;

const clamp = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v;
const cc = s => s.charCodeAt(0);
const strs = []; const S = c => strs[c] || (strs[c] = String.fromCharCode(c));
const RAMP = [..." .:-=+*#%@"].map(cc);
const rc = v => RAMP[clamp((v * RAMP.length) | 0, 0, RAMP.length - 1)];
const DC = [cc('-'), cc('\\'), cc('|'), cc('/')];
function dirChar(dx, dy) { let a = Math.atan2(dy, dx); if (a < 0) a += Math.PI; return DC[Math.round(a / (Math.PI / 4)) % 4]; }
function put(x, y, c, l) { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= cols || y >= rows) return; const i = y * cols + x; if (l > lvl[i]) { lvl[i] = l; chars[i] = c; } }
function set(x, y, c, l) { if (x < 0 || y < 0 || x >= cols || y >= rows) return; const i = y * cols + x; lvl[i] = l; chars[i] = c; }
function palette(stops, n) {
  const out = [null];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1) * (stops.length - 1), k = Math.min(stops.length - 2, Math.floor(t)), f = t - k, a = stops[k], b = stops[k + 1];
    out.push(`rgb(${a.map((v, j) => Math.round(v + (b[j] - v) * f)).join(',')})`);
  }
  return out;
}
function mk(o) { o.n = o.pal.length - 1; o.lv = v => 1 + clamp((v * o.n) | 0, 0, o.n - 1); return o; }

function resize() {
  const dpr = opt.dpr || 1;
  W = opt.w; H = opt.h;
  cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.font = `${FS}px ui-monospace,"DejaVu Sans Mono",Menlo,Consolas,monospace`;
  ctx.textBaseline = 'top';
  cw = ctx.measureText('M').width; ch = Math.round(FS * 1.18);
  if (fitted) { cw = Math.max(2, Math.round(.6 * FS * dpr)) / dpr; ch = Math.max(4, Math.round(1.18 * FS * dpr)) / dpr; }   // pictures: whole pixels, for the graphics card
  cols = Math.ceil(W / cw); rows = Math.ceil(H / ch); AR = ch / cw; N = cols * rows;
  chars = new Uint16Array(N); lvl = new Uint8Array(N); order = new Int32Array(N);
  cbuf = new Uint16Array(N); TEX = new Float32Array(N);
  for (let i = 0; i < N; i++) TEX[i] = (hsh(i % cols, (i / cols) | 0) - .5) * .22;
  if (M.last < 0) { M.x = M.tx = cols / 2; M.y = M.ty = rows / 2; }
  for (const s of scenes) s.ready = false;
}

// ---------- input ----------
const M = { x: 0, y: 0, tx: 0, ty: 0, speed: 0, last: -1, inside: false };
const ripples = [];
function click(x, y) { ripples.push({ x, y, t: now }); const s = scenes[cur]; if (s.ready && s.click) s.click(x, y); }
// As a Plasma wallpaper the page gets no mouse events (the desktop layer sits on top), so the
// wallpaper's QML watches the pointer and calls these with page pixel coordinates.

// ---------- audio (optional, music/mic reactive) ----------
let A = 0, analyser = null, fbuf, stream, actx;
function readAudio() {
  if (!analyser) { A *= 0.92; return; }
  analyser.getByteFrequencyData(fbuf); let s = 0; for (let i = 1; i < 24; i++) s += fbuf[i];
  A += (clamp(s / (23 * 255) * 1.7) - A) * 0.3;
}

// ---------- scenes ----------
const scenes = [
mk({ name: 'Rain', bg: '#010604', pal: palette([[0, 30, 12], [0, 120, 50], [60, 230, 120], [230, 255, 235]], 14),
  init() { this.g = new Uint16Array(N); for (let i = 0; i < N; i++) this.g[i] = 33 + Math.random() * 94 | 0; this.d = []; for (let c = 0; c < cols; c++) this.d.push(this.drop(true)); },
  drop(first) { return { y: first ? Math.random() * rows * 1.5 - rows * .5 : -Math.random() * rows * .4, v: 7 + Math.random() * 22, len: 6 + Math.random() * rows * .5 | 0 }; },
  click(x, y) { for (let c = Math.max(0, x - 14 | 0); c < Math.min(cols, x + 14); c++) { const d = this.d[c]; d.y = y + Math.random() * 3; d.v = 20 + Math.random() * 25; } },
  step(t, dt) {
    const g = this.g; for (let k = 0; k < N / 30; k++) g[Math.random() * N | 0] = 33 + Math.random() * 94 | 0;
    const sp = 1 + A * 2.5, Rr = 16;
    for (let c = 0; c < cols; c++) {
      const d = this.d[c]; d.y += d.v * dt * sp; if (d.y - d.len > rows) this.d[c] = this.drop(false);
      const hy = Math.floor(d.y);
      for (let k = 0; k < d.len; k++) {
        const r = hy - k; if (r < 0) break; if (r >= rows) continue;
        const dx = c - M.x, dy = (r - M.y) * AR, dist = Math.hypot(dx, dy); let x = c, boost = 0;
        if (dist < Rr) { const f = 1 - dist / Rr; x = c + (dx >= 0 ? 1 : -1) * f * f * 9; boost = f * .35; }
        const v = k === 0 ? 1 : (1 - k / d.len) * .8 + boost;
        put(x, r, k === 0 ? (33 + Math.random() * 94 | 0) : g[r * cols + c], this.lv(v));
      }
    }
  } }),

mk({ name: 'Plasma', bg: '#06010c', pal: palette([[30, 5, 60], [110, 25, 150], [235, 60, 140], [255, 165, 80], [255, 245, 205]], 16),
  init() {},
  step(t) {
    const mx = M.x, my = M.y, rp = ripples.filter(r => now - r.t < 3), amp = 1.1 + A * 2.5;
    for (let y = 0; y < rows; y++) {
      const sy = Math.sin(y * .16 - t * .6);
      for (let x = 0; x < cols; x++) {
        const dx = x - mx, dy = (y - my) * AR, d = Math.sqrt(dx * dx + dy * dy);
        let v = Math.sin(x * .06 + t * .9) + sy + Math.sin(x * .035 + y * .09 + t * .45) + Math.sin(d * .2 - t * 3.2) * Math.exp(-d * .025) * amp;
        for (const r of rp) { const ex = x - r.x, ey = (y - r.y) * AR, e = Math.sqrt(ex * ex + ey * ey), age = now - r.t, w = e - age * 45; v += 2.6 * Math.exp(-age * 1.1) * Math.exp(-w * w / 40); }
        v = (v + 3.2) / 7.4; if (v < .12) continue;
        const i = y * cols + x; lvl[i] = this.lv(v); chars[i] = rc(v);
      }
    }
  } }),

mk({ name: 'Warp', bg: '#000004', pal: palette([[15, 15, 50], [60, 80, 190], [150, 190, 255], [255, 255, 255]], 12),
  init() { this.s = []; for (let i = 0; i < 700; i++) this.s.push(this.ns(Math.random())); this.boost = 0; },
  ns(z) { return { x: (Math.random() * 2 - 1) * 1.6, y: (Math.random() * 2 - 1) * 1.6, z: Math.max(.05, z) }; },
  click() { this.boost = 4; },
  step(t, dt) {
    this.boost *= Math.pow(.25, dt);
    const sp = (.18 + A * 1.4 + Math.min(M.speed * .004, .8) + this.boost * .5) * dt;
    const cx = M.x, cy = M.y, kx = cols * .2, ky = kx / AR;
    for (const s of this.s) {
      const pz = s.z; s.z -= sp;
      if (s.z <= .03) { Object.assign(s, this.ns(1)); continue; }
      const X = cx + s.x / s.z * kx, Y = cy + s.y / s.z * ky;
      if (X < -5 || X > cols + 5 || Y < -5 || Y > rows + 5) { Object.assign(s, this.ns(1)); continue; }
      const X0 = cx + s.x / pz * kx, Y0 = cy + s.y / pz * ky, b = clamp(1.15 - s.z);
      const ddx = X - X0, ddy = Y - Y0, steps = Math.min(14, Math.ceil(Math.max(Math.abs(ddx), Math.abs(ddy))));
      if (steps > 1) { const c = dirChar(ddx, ddy * AR); for (let k = 1; k < steps; k++) { const f = k / steps; put(X0 + ddx * f, Y0 + ddy * f, c, this.lv(b * f * .7)); } }
      put(X, Y, cc(s.z < .2 ? '@' : s.z < .4 ? '*' : s.z < .7 ? '+' : '.'), this.lv(b));
    }
  } }),

mk({ name: 'Tide', bg: '#01030b', pal: palette([[5, 12, 35], [15, 45, 95], [45, 115, 175], [160, 215, 240], [255, 252, 235]], 14),
  init() {
    this.hz = Math.floor(rows * .6); this.st = [];
    for (let i = 0; i < cols * this.hz / 40; i++) this.st.push({ x: Math.random() * cols | 0, y: Math.random() * (this.hz - 4) | 0, f: .5 + Math.random() * 2, p: Math.random() * 7 });
    const ph = [Math.random() * 9, Math.random() * 9, Math.random() * 9]; this.ri = new Float32Array(cols);
    for (let x = 0; x < cols; x++) this.ri[x] = Math.max(0, (Math.sin(x * .045 + ph[0]) * .5 + Math.sin(x * .11 + ph[1]) * .3 + Math.sin(x * .023 + ph[2]) * .6 + .4) * rows * .09);
  },
  step(t) {
    const hz = this.hz, mx = M.x, my = clamp(M.y, 4, hz - 6);
    for (const s of this.st) { const b = .5 + .5 * Math.sin(t * s.f + s.p); if (b < .35) continue; put(s.x, s.y, cc(b > .92 ? '*' : b > .7 ? '+' : '.'), this.lv(b * .45)); }
    const Rm = 5.5, ry = Math.ceil(Rm / AR), rx = Math.ceil(Rm);
    for (let dy = -ry; dy <= ry; dy++) for (let dx = -rx; dx <= rx; dx++) {
      const d = Math.hypot(dx, dy * AR) / Rm; if (d > 1) continue;
      const sh = .78 + .22 * Math.sin((dx + 3) * 1.3) * Math.sin((dy + 2) * 2.1);
      put(mx + dx, my + dy, rc(clamp(1.05 - d * .35) * sh), this.lv(.75 + .25 * (1 - d)));
    }
    for (let x = 0; x < cols; x++) {
      const h = Math.round(this.ri[x]); if (h < 1) continue;
      const sl = this.ri[Math.min(cols - 1, x + 1)] - this.ri[Math.max(0, x - 1)];
      set(x, hz - h, cc(sl > .6 ? '/' : sl < -.6 ? '\\' : '^'), 3);
      for (let y = hz - h + 1; y < hz; y++) set(x, y, cc(':'), 1);
    }
    const rp = ripples.filter(r => now - r.t < 4 && r.y > hz);
    for (let y = hz; y < rows; y++) {
      const dep = (y - hz) / (rows - hz), sc = .3 + dep * 1.2, wid = 1.5 + dep * 9;
      for (let x = 0; x < cols; x++) {
        let w = Math.sin(x * .14 / sc + t * 1.3 + y * .8) + .6 * Math.sin(x * .05 / sc - t * .7 + y * .35) + .4 * Math.sin((x + y * 3) * .2 / sc + t * 2.1);
        for (const r of rp) { const ex = x - r.x, ey = (y - r.y) * AR, e = Math.sqrt(ex * ex + ey * ey), age = now - r.t, ring = e - age * 14; w += 2.2 * Math.exp(-age * .8) * Math.exp(-ring * ring / 18) * Math.cos(ring * .9); }
        w *= 1 + A * .8;
        const ox = x - mx, refl = Math.exp(-ox * ox / (2 * wid * wid)) * (.55 + .45 * Math.sin(x * 1.7 + y * 2.3 + t * 4));
        const b = .08 + dep * .12 + .14 * Math.max(0, w) + refl * .75 * (w > -.4 ? 1 : .35);
        if (b < .1) continue;
        set(x, y, cc(w > 1.5 ? '*' : w > .9 ? '^' : w > .2 ? '~' : w > -.5 ? '-' : '.'), this.lv(b));
      }
    }
  } }),

mk({ name: 'Ember', bg: '#070100', pal: palette([[40, 2, 0], [150, 20, 0], [235, 85, 5], [255, 185, 40], [255, 250, 215]], 16),
  init() { this.h = new Float32Array(N); this.burst = null; },
  click(x, y) { this.burst = { x, y, t: now }; },
  stamp(cx, cy, R, s) {
    const h = this.h, ry = Math.ceil(R / AR);
    for (let y = Math.floor(cy) - ry; y <= cy + ry; y++) for (let x = Math.floor(cx - R); x <= cx + R; x++) {
      if (x < 0 || y < 0 || x >= cols || y >= rows) continue;
      const d = Math.hypot(x - cx, (y - cy) * AR) / R; if (d < 1) { const i = y * cols + x; h[i] = Math.max(h[i], s * (1 - d * d)); }
    }
  },
  step(t) {
    const h = this.h, base = .62 + A * .45, dec = 2.4 / rows / (1 + A * .8);
    for (let x = 0; x < cols; x++) h[(rows - 1) * cols + x] = clamp(base + (Math.random() - .5) * .5 + .18 * Math.sin(x * .07 + t * 1.7));
    this.stamp(M.x, M.y, 3.2 + A * 3, 1);
    if (this.burst && now - this.burst.t < .5) this.stamp(this.burst.x, this.burst.y, 10 * (1 - (now - this.burst.t) / .5) + 2, 1.3);
    for (let y = 0; y < rows - 1; y++) {
      const row = y * cols, below = row + cols;
      for (let x = 0; x < cols; x++) { const r = Math.random(); let nx = x + ((r * 3) | 0) - 1; if (nx < 0) nx = 0; else if (nx >= cols) nx = cols - 1; h[row + nx] = Math.max(0, h[below + x] - r * dec * 2); }
    }
    for (let i = 0; i < N; i++) { const v = h[i]; if (v < .06) continue; lvl[i] = this.lv(v); chars[i] = rc(v); }
  } }),

mk({ name: 'Field', bg: '#000708', pal: palette([[0, 30, 35], [0, 95, 95], [30, 195, 160], [190, 255, 130]], 12),
  init() { this.tr = new Float32Array(N); this.dc = new Uint16Array(N); this.p = []; const np = Math.min(2600, N / 6 | 0); for (let i = 0; i < np; i++) this.p.push(this.np()); },
  np() { return { x: Math.random() * cols, y: Math.random() * rows, vx: 0, vy: 0 }; },
  click(x, y) { for (const p of this.p) { const dx = p.x - x, dy = (p.y - y) * AR, d = Math.hypot(dx, dy) + .01; if (d < 20) { const f = (1 - d / 20) * 60; p.vx += dx / d * f; p.vy += dy / d * f; } } },
  step(t, dt) {
    const tr = this.tr, dc = this.dc, dec = Math.pow(.04, dt), damp = Math.pow(.05, dt);
    for (let i = 0; i < N; i++) tr[i] *= dec;
    const sp = 7 + A * 30, Rv = 18, cx = cols * .5, cy = rows * .5;
    for (const p of this.p) {
      const a = (Math.sin(p.x * .045 + t * .15) + Math.sin(p.y * .11 - t * .11) + Math.sin(p.x * .02 - p.y * .05 + t * .07) + Math.sin(Math.hypot(p.x - cx, (p.y - cy) * AR) * .04 - t * .2)) * 1.4;
      let vx = Math.cos(a), vy = Math.sin(a);
      const dx = p.x - M.x, dy = (p.y - M.y) * AR, d = Math.hypot(dx, dy) + .01;
      if (d < Rv) { const f = (1 - d / Rv) * 3.5; vx += -dy / d * f - dx / d * f * .25; vy += dx / d * f - dy / d * f * .25; }
      const ux = vx * sp + p.vx, uy = vy * sp + p.vy;
      p.x += ux * dt; p.y += uy * dt / AR; p.vx *= damp; p.vy *= damp;
      if (p.x < 0 || p.y < 0 || p.x >= cols || p.y >= rows || Math.random() < dt * .15) { Object.assign(p, this.np()); continue; }
      const i = (p.y | 0) * cols + (p.x | 0); tr[i] = 1; dc[i] = dirChar(ux, uy);
    }
    for (let i = 0; i < N; i++) { const v = tr[i]; if (v < .05) continue; lvl[i] = this.lv(v); chars[i] = dc[i]; }
  } }),

(() => {
  const G = 10, I = 12;
  const gp = palette([[22, 22, 28], [120, 118, 126], [238, 234, 226]], G), ip = palette([[8, 35, 42], [0, 135, 140], [110, 220, 170], [255, 214, 110]], I);
  const gl = v => 1 + clamp((v * G) | 0, 0, G - 1), il = v => G + 1 + clamp((v * I) | 0, 0, I - 1);
  return mk({ name: 'Eye', bg: '#030304', pal: [null, ...gp.slice(1), ...ip.slice(1)],
    init() { this.next = now + 1.5; this.bt = -9; this.ix = 0; this.iy = 0; },
    click() { this.bt = now; this.next = now + 2 + Math.random() * 4; },
    step(t, dt) {
      const cx = cols / 2, cy = rows / 2;
      const a = Math.min(cols * .4, rows * AR * .3 / .46), b = a * .46, ri = b * .8;
      // blink: close fast, open a bit slower; sometimes a double blink
      if (now > this.next) { this.bt = now; this.next = now + (Math.random() < .2 ? .4 : 2 + Math.random() * 5); }
      const p = (now - this.bt) / .28;
      let o = p < 0 || p > 1 ? 1 : p < .4 ? 1 - p / .4 : (p - .4) / .6; o = o * o * (3 - 2 * o);
      const open = o * (1 + clamp(M.speed * .002, 0, .12));      // widens when the pointer moves fast
      // gaze follows the pointer
      const gx = M.x - cx, gy = (M.y - cy) * AR, gd = Math.hypot(gx, gy);
      const tx = clamp(gx * .3, -(a - ri * 1.1), a - ri * 1.1), ty = clamp(gy * .3, -b * .3, b * .3);
      const kk = Math.min(1, dt * 14); this.ix += (tx - this.ix) * kk; this.iy += (ty - this.iy) * kk;
      const rp = ri * (.26 + .22 * clamp(gd / (a * 2.5)) + A * .3);   // pupil: narrow when close, wide with sound
      const topAt = u => -b * Math.pow(Math.max(0, 1 - u * u), .8) * open, botAt = u => b * .8 * Math.pow(Math.max(0, 1 - u * u), .8) * open;
      for (let y = 0; y < rows; y++) {
        const py = (y - cy) * AR;
        for (let x = 0; x < cols; x++) {
          const px = x - cx, u = px / a;
          if (Math.abs(u) < 1) {
            const top = topAt(u), bot = botAt(u);
            if (py > top && py < bot) {
              const dx = px - this.ix, dy = py - this.iy, d = Math.hypot(dx, dy), shade = clamp((py - top) / (b * .4));
              if (d < rp) {
                if (Math.hypot(dx + rp * .35, dy + rp * .35) < rp * .3) set(x, y, cc('@'), gl(1));
                else if (d > rp * .82) set(x, y, cc('.'), il(.05));
              } else if (d < ri) {
                const th = Math.atan2(dy, dx), st = .5 + .5 * Math.sin(th * 23 + Math.sin(th * 7) * 2), r = (d - rp) / (ri - rp);
                let v = (.3 + .4 * st * (1 - r * .4) + .25 * (1 - r) - (r > .86 ? .4 : 0)) * (.5 + .5 * shade) + A * .2;
                set(x, y, rc(clamp(v) * .9 + .1), il(v));
              } else {
                const v = (.22 + .5 * (1 - u * u)) * (.3 + .7 * shade) - (d < ri * 1.1 ? .12 : 0);
                set(x, y, rc(clamp(v) * .45 + .1), gl(v));
              }
              continue;
            }
          }
          const r = Math.hypot(px, py) / a, v = .5 + .5 * Math.sin(r * 9 - t * 1.4);   // faint pulsing rings
          if (v > .88 && r > 1.05) set(x, y, cc(r < 1.6 ? ':' : '.'), gl(.08 + A * .2));
        }
      }
      // lids and lashes
      for (let x = 0; x < cols; x++) {
        const u = (x - cx) / a; if (Math.abs(u) >= 1) continue;
        const top = topAt(u), bot = botAt(u), sT = topAt(u + .5 / a) - topAt(u - .5 / a), sB = botAt(u + .5 / a) - botAt(u - .5 / a);
        const yt = Math.round(cy + top / AR - .5), yb = Math.round(cy + bot / AR + .5);
        set(x, yt, dirChar(1, sT), gl(.95));
        set(x, yb, dirChar(1, sB), gl(.55));
        if (x % 4 === 0 && Math.abs(u) < .85) {
          const dy0 = open > .25 ? -1 : 1, dx0 = u * 1.3, n = Math.hypot(dx0, dy0), ux = dx0 / n, uy = dy0 / n;
          const len = AR * (.9 + 1.4 * (1 - u * u)), c = dirChar(ux, uy);
          for (let s = AR * .6; s < len; s += .6) put(x + ux * s, yt + uy * s / AR, c, gl(.8));
        }
      }
    } });
})(),

mk({ name: 'Valley', bg: '#07040f', pal: palette([[22, 10, 42], [72, 30, 92], [176, 58, 112], [248, 138, 92], [255, 226, 166]], 16),
  init() {
    this.layers = [0, 1, 2, 3].map(k => ({ ph: [Math.random() * 9, Math.random() * 9, Math.random() * 9], base: .5 + k * .1, amp: .17 - k * .025, depth: .15 + k * .32, k }));
    this.birds = []; this.nextBird = now + 2;
  },
  click(x, y) { for (let i = 0; i < 7; i++) this.birds.push({ x: x + Math.random() * 4 - 2, y: y + Math.random() * 2 - 1, v: (Math.random() < .5 ? -1 : 1) * (8 + Math.random() * 8), vy: -2 - Math.random() * 3, p: Math.random() * 6 }); },
  ridge(L, x) { const p = L.ph; return L.base - L.amp * (Math.sin(x * .021 + p[0]) * .55 + Math.sin(x * .057 + p[1]) * .3 + Math.sin(x * .13 + p[2]) * .15); },
  step(t, dt) {
    const px = M.x / cols - .5, py = M.y / rows - .5;
    const sunX = cols * (.5 - px * .06), sunY = rows * (.33 + .03 * Math.sin(t * .05)) - py * rows * .03, Rs = Math.min(cols, rows * AR) * .07;
    for (let y = 0; y < rows * .8; y++) {
      const g = y / rows;
      for (let x = 0; x < cols; x++) {
        const h = ((x * 73856093) ^ (y * 19349663)) >>> 0, r = (h % 1000) / 1000;
        const ds = Math.hypot(x - sunX, (y - sunY) * AR);
        if (ds < Rs) { set(x, y, rc(1 - ds / Rs * .35), this.lv(.92 + A * .08)); continue; }
        const halo = Math.max(0, 1 - ds / (Rs * 3.2));
        const cl = Math.sin(x * .035 + t * .12 + y * .45) + .6 * Math.sin(x * .085 - t * .08 + y * .9);
        if (g < .5 && cl > 1.15) { set(x, y, cc(cl > 1.4 ? '=' : '~'), this.lv(.28 + g * .4 + halo * .3)); continue; }
        const v = .08 + g * .5 + halo * .35;
        if (r < v * .5) set(x, y, cc(v > .45 ? ':' : '.'), this.lv(v * .62));
      }
    }
    for (const L of this.layers) {
      const sx = px * L.depth * 40, sy = py * L.depth * 3, lev = this.lv(.6 - L.k * .14), tex = cc('.:+#'[L.k]);
      for (let x = 0; x < cols; x++) {
        const top = Math.round(this.ridge(L, x + sx) * rows + sy), sl = this.ridge(L, x + sx + 1) - this.ridge(L, x + sx - 1);
        set(x, top, cc(sl < -.004 ? '/' : sl > .004 ? '\\' : '^'), Math.min(this.n, lev + 2));
        for (let y = Math.max(0, top + 1); y < rows; y++) set(x, y, ((x * 31 + y * 17) % (5 - L.k)) ? 32 : tex, lev);
      }
    }
    const wind = Math.sin(t * .7) * .6 + clamp(M.speed * .01, 0, 1.5) + A * 2;
    for (let x = 0; x < cols; x++) {
      const hgt = 1 + ((x * 7) % 3);
      for (let k = 0; k < hgt; k++) { const a = Math.sin(x * .3 + t * 2.2) * .5 + wind * (k + 1) * .35; set(x + Math.round(a * k * .5), rows - 1 - k, dirChar(a, -1), this.lv(.35 + k * .05)); }
    }
    if (now > this.nextBird) { this.nextBird = now + 3 + Math.random() * 6; const n = 1 + Math.random() * 4 | 0, y0 = rows * (.12 + Math.random() * .25); for (let i = 0; i < n; i++) this.birds.push({ x: -2 - i * 2, y: y0 + i * .6, v: 7 + Math.random() * 3, vy: 0, p: Math.random() * 6 }); }
    this.birds = this.birds.filter(b => b.x > -10 && b.x < cols + 10 && b.y > -5);
    for (const b of this.birds) {
      const dx = b.x - M.x, dy = (b.y - M.y) * AR, d = Math.hypot(dx, dy);
      if (d < 10) { b.vy -= (10 - d) * dt * 2; b.v += Math.sign(dx || 1) * (10 - d) * dt; }
      b.x += b.v * dt; b.y += b.vy * dt; b.vy *= Math.pow(.3, dt);
      set(Math.round(b.x), Math.round(b.y), cc(Math.sin(t * 9 + b.p) > 0 ? 'v' : '-'), this.lv(.15));
    }
  } }),
];

// ---------- painted landscapes: every character gets its own colour ----------
// Dense text, full colour, slow ambient motion, and each scene answers the pointer and clicks.
const DENSE = [..." .'^\",:;Il!i><~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"].map(cc);
let R = 0, G = 0, B = 0, cbuf, TEX;
const k12 = (r, g, b) => (((r < 0 ? 0 : r > 255 ? 255 : r) >> 4) << 8) | (((g < 0 ? 0 : g > 255 ? 255 : g) >> 4) << 4) | ((b < 0 ? 0 : b > 255 ? 255 : b) >> 4);
const HEX = []; for (let k = 0; k < 4096; k++) HEX.push('#' + k.toString(16).padStart(3, '0'));
function hsh(x, y) { let h = (Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
function vn(x, y) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const a = hsh(xi, yi), b = hsh(xi + 1, yi), c = hsh(xi, yi + 1), d = hsh(xi + 1, yi + 1);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
function fbm(x, y, o) { let s = 0, a = .5, f = 1, n = 0; for (let i = 0; i < o; i++) { s += a * vn(x * f + i * 17.3, y * f); n += a; f *= 2.03; a *= .5; } return s / n; }
function grad(st, t) { t = clamp(t) * (st.length - 1); const k = Math.min(st.length - 2, t | 0), f = t - k, a = st[k], b = st[k + 1]; R = a[0] + (b[0] - a[0]) * f; G = a[1] + (b[1] - a[1]) * f; B = a[2] + (b[2] - a[2]) * f; }
function tint(c, f) { R += (c[0] - R) * f; G += (c[1] - G) * f; B += (c[2] - B) * f; }
function glow(c, f) { R += c[0] * f; G += c[1] * f; B += c[2] * f; }
function shade(f) { R *= f; G *= f; B *= f; }
// thin characters cover little of their cell, so colours are pushed brighter and darker cells still get fairly dense glyphs
let GAIN = 1.6;   // set per scene: night scenes need more, daylight less
function out(i, ch) {
  const v = (R * .3 + G * .59 + B * .11) / 255; if (v < .02) return;
  cbuf[i] = k12(R * GAIN, G * GAIN, B * GAIN) + 1;
  chars[i] = ch || DENSE[clamp(((Math.pow(clamp(v * GAIN), .7) * .78 + .08 + TEX[i]) * (DENSE.length - 1)) | 0, 1, DENSE.length - 1)];   // tops out at mid-dense letters
}
// add light on top of what is already painted (sparks, fireflies, meteors)
function dot(x, y, c, f, ch) {
  x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= cols || y >= rows) return;
  const i = y * cols + x, k = cbuf[i] - 1;
  if (k >= 0) { R = (k >> 8) * 17; G = ((k >> 4) & 15) * 17; B = (k & 15) * 17; } else R = G = B = 0;
  glow(c, f); cbuf[i] = k12(R, G, B) + 1; if (ch) chars[i] = ch; else if (k < 0) chars[i] = cc('.');
}
function drawRGB(bg) {
  ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
  const cnt = new Int32Array(4098);
  for (let i = 0; i < N; i++) cnt[cbuf[i] + 1]++;
  for (let k = 1; k <= 4097; k++) cnt[k] += cnt[k - 1];
  const pos = cnt.slice();
  for (let i = 0; i < N; i++) { const k = cbuf[i]; if (k) order[pos[k]++] = i; }
  for (let k = 1; k <= 4096; k++) {
    const a = cnt[k], b = cnt[k + 1]; if (a === b) continue;
    ctx.fillStyle = HEX[k - 1];
    for (let j = a; j < b; j++) { const i = order[j]; ctx.fillText(S(chars[i]), (i % cols) * cw, ((i / cols) | 0) * ch); }
  }
}
const scn = o => Object.assign(o, { rgb: true, fs: o.fs || .78 });
function star(x, y, t, dens) {
  const h = hsh(x * 7 + 3, y * 13 + 1); if (h < dens) return 0;
  return (h - dens) / (1 - dens) * (.45 + .55 * Math.sin(t * (1 + (h * 977 % 3)) + h * 99));
}
// mountain ranges: rocky, lit from the pointer's side, snow on the high peaks
function ranges(defs) { return defs.map((d, k) => Object.assign({ k, tp: new Float32Array(cols) }, d)); }
function rangeTops(Ls, px) {
  for (const L of Ls) {
    const sx = px * L.depth * .05;
    for (let x = 0; x < cols; x++) { const n = clamp((fbm((x / cols + sx) * L.f, L.seed, 5) - .22) * 1.9); L.tp[x] = (L.base - L.amp * n) * rows; }
  }
}
function rock(L, x, y, light) {
  const tp = L.tp, top = tp[x], d = (y - top) / rows, sl = tp[x < cols - 1 ? x + 1 : x] - tp[x > 0 ? x - 1 : x];
  grad(L.rock, clamp(d * 3.2));
  const lit = clamp(.5 + sl * light * .45);
  shade(.5 + lit * .9);
  if (L.snow) {
    const sd = (1 - top / rows - L.line) * rows * .55 * (.45 + vn(x * .4, y * .6));
    if (y - top < sd) { const c = L.snow, f = .55 + lit * .55; R = c[0] * f; G = c[1] * f; B = c[2] * f; }
  }
  shade(.82 + .32 * vn(x * .55 + L.k * 9, y * .3));
  tint(L.haze, L.hz);
}
function rangeAt(Ls, x, y, light) { for (let k = Ls.length - 1; k >= 0; k--) if (y >= Ls[k].tp[x]) { rock(Ls[k], x, y, light); return true; } return false; }
// ripples on water, squashed by perspective
function rippleAt(rings, x, y) {
  let w = 0;
  for (const r of rings) {
    const age = now - r.t, rad = age * 13, ex = x - r.x; if (ex > rad + 7 || ex < -rad - 7) continue;
    const ey = (y - r.y) * AR * 2.6, ring = Math.hypot(ex, ey) - rad; if (ring * ring > 70) continue;
    w += r.a * Math.exp(-age * .75) * Math.exp(-ring * ring / 12) * Math.cos(ring * 1.25);
  }
  return w;
}
function wakeTrail(rings, hz) {   // the pointer drags through the water
  if (M.y > hz + .5 && M.speed > 3 && now - (rings.last || 0) > .1) { rings.push({ x: M.x, y: M.y, t: now, a: .8 }); rings.last = now; }
  while (rings.length && now - rings[0].t > 4) rings.shift();
  if (rings.length > 60) rings.splice(0, rings.length - 60);
}
// a still lake mirroring whatever s.above() paints, broken up by waves and ripples
function water(s, t, hz, mul, glit) {
  for (let y = hz; y < rows; y++) {
    const dep = (y - hz) / (rows - hz + 1), sc = .25 + dep;
    for (let x = 0; x < cols; x++) {
      let w = Math.sin(x * .2 / sc + t * 1.1 + y * 1.7) * .4 + Math.sin(x * .055 / sc - t * .45 + y * .6) * .35 + Math.sin((x * .5 + y * 4) / sc + t * 2.2) * .2;
      w += rippleAt(s.rings, x, y);
      const ry = Math.round(hz - 1 - (y - hz) * .9 + w * (.5 + dep * 2.5));
      s.above(x, clamp(ry, 0, hz - 1), t);
      R *= mul[0]; G *= mul[1]; B *= mul[2];
      if (glit) { const sg = 1.2 + dep * 11, gx = x - glit.x, g = Math.exp(-gx * gx / (2 * sg * sg)); if (g > .02) glow(glit.c, g * clamp(w + .3) * .9); }
      glow([70, 90, 120], clamp(w - .45) * .3);
      out(y * cols + x, w > .8 ? cc('~') : w > .35 ? cc('-') : w < -.75 ? cc('.') : w < -.35 ? cc('_') : 0);
    }
  }
}
function meteors(list, dt) {
  for (const m of list) {
    m.x += m.vx * dt; m.y += m.vy * dt; const age = now - m.t, f = clamp(1 - age / 1.6);
    for (let k = 0; k < 16; k++) { const q = k / 16; dot(m.x - m.vx * q * .35, m.y - m.vy * q * .35, [255, 250, 230], f * (1 - q) * 1.2, k === 0 ? cc('*') : cc(q < .4 ? '=' : '-')); }
  }
  return list.filter(m => now - m.t < 1.6);
}
const shoot = (list, x, y) => list.push({ x, y, vx: -(28 + Math.random() * 18) * (Math.random() < .5 ? -1 : 1), vy: 9 + Math.random() * 6, t: now });
// pine trees, drawn once into a mask that scrolls for parallax. 1 = tree or ground, 2 = an upper edge (snow sits there)
function pines(seed, W2, ground, hmin, hmax, gap) {
  const m = new Uint8Array(W2 * rows); let r = seed * 7919 + 1;
  const rand = () => (r = (r * 16807) % 2147483647) / 2147483647;
  for (let x = 0; x < W2; x++) { const g = Math.round(ground + Math.sin(x * .04 + seed) * 1.3 + Math.sin(x * .13 + seed * 2) * .5); for (let y = Math.max(0, g); y < rows; y++) m[y * W2 + x] = 1; }
  for (let x = -4; x < W2 + 4;) {
    const h = hmin + rand() * (hmax - hmin), top = ground - h, tiers = 3 + ((h / 3.5) | 0), base = .22 * h * AR;
    for (let y = Math.max(0, Math.floor(top)); y <= ground + 1 && y < rows; y++) {
      const f = (y - top) / h, tier = (f * tiers) % 1, hw = (.03 + f * (.5 + .5 * tier)) * base;
      for (let dx = -Math.ceil(hw); dx <= hw; dx++) { const xx = Math.round(x + dx); if (xx >= 0 && xx < W2) m[y * W2 + xx] = 1; }
    }
    x += base * (.55 + rand() * gap);
  }
  for (let y = 1; y < rows; y++) for (let x = 0; x < W2; x++) { const j = y * W2 + x; if (m[j] && !m[j - W2]) m[j] = 2; }
  return m;
}

scenes.push(

scn({ name: 'Lake', gain: 2.5, bg: '#03050c',
  init() {
    this.hz = Math.round(rows * .6); this.rings = []; this.met = [];
    this.L = ranges([
      { seed: 3.1, base: .5, amp: .34, f: 3.2, depth: .2, rock: [[74, 84, 138], [26, 30, 66]], snow: [214, 222, 246], line: .56, haze: [44, 54, 100], hz: .3 },
      { seed: 8.7, base: .56, amp: .24, f: 5.5, depth: .45, rock: [[54, 60, 108], [18, 22, 48]], snow: [176, 186, 226], line: .58, haze: [32, 38, 78], hz: .16 },
      { seed: 5.2, base: .6, amp: .09, f: 10, depth: .85, rock: [[26, 36, 56], [10, 15, 26]], snow: null, haze: [16, 22, 40], hz: .04 }]);
    this.sky = [[6, 9, 26], [16, 22, 56], [42, 52, 96]];
    this.moon = { x: cols * .76, y: rows * .085 }; this.Rm = Math.max(3, cols * .028);
  },
  click(x, y) { if (y >= this.hz) this.rings.push({ x, y, t: now, a: 2.6 }); else shoot(this.met, x, y); },
  above(x, y, t) {
    if (rangeAt(this.L, x, y, this.light)) return;
    grad(this.sky, y / this.hz);
    const dm = Math.hypot(x - this.moon.x, (y - this.moon.y) * AR), Rm = this.Rm;
    if (dm < Rm) { const c = .82 + .18 * vn(x * .6, y * 1.1); R = 240 * c; G = 234 * c; B = 206 * c; return; }
    const halo = Math.max(0, 1 - dm / (Rm * 7)); glow([110, 110, 135], halo * halo * .6);
    const pd = Math.hypot(x - M.x, (y - M.y) * AR), part = clamp(pd / 16);   // the clouds open up around the pointer
    const cl = clamp((fbm(x / cols * 5 + t * .012, y / rows * 16, 3) - .5) * 3.2) * part;
    if (cl > 0) tint([82 + halo * 90, 88 + halo * 80, 128 + halo * 60], cl * .85);
    const s = star(x, y, t, .982); if (s > 0) glow([210, 215, 255], s * (1 - cl) * .9);
  },
  step(t, dt) {
    const px = M.x / cols - .5; this.light = (this.moon.x / cols - .5) * 2 || .3;
    rangeTops(this.L, px); wakeTrail(this.rings, this.hz);
    for (let y = 0; y < this.hz; y++) for (let x = 0; x < cols; x++) { this.above(x, y, t); out(y * cols + x); }
    water(this, t, this.hz, [.4, .47, .62], { x: this.moon.x, c: [235, 220, 170] });
    this.met = meteors(this.met, dt);
  } }),

scn({ name: 'Aurora', gain: 2.3, bg: '#02030a',
  init() {
    this.hz = Math.round(rows * .7); this.rings = []; this.pulses = [];
    this.L = ranges([
      { seed: 12.4, base: .58, amp: .3, f: 4, depth: .25, rock: [[60, 78, 112], [20, 28, 50]], snow: [196, 214, 236], line: .5, haze: [26, 40, 70], hz: .25 },
      { seed: 2.9, base: .66, amp: .16, f: 7, depth: .6, rock: [[34, 46, 70], [10, 16, 30]], snow: [150, 170, 200], line: .42, haze: [14, 22, 40], hz: .1 }]);
    this.sky = [[2, 4, 16], [6, 12, 36], [14, 30, 58]];
  },
  click(x, y) { this.pulses.push({ x, t: now }); if (y >= this.hz) this.rings.push({ x, y, t: now, a: 1.6 }); },
  above(x, y, t) {
    if (rangeAt(this.L, x, y, -.4)) { tint([40, 200, 140], this.lit[x] * .18); return; }
    grad(this.sky, y / this.hz);
    const s = star(x, y, t, .984); if (s > 0) glow([200, 210, 255], s * .8);
    // two curtains of light
    const u = x / cols;
    for (let c = 0; c < 2; c++) {
      const yb = this.base[c * cols + x], h = (yb - y) / (rows * (.32 - c * .08));
      if (h < -.12) continue;
      const a = h > 0 ? Math.exp(-h * 2.4) : Math.exp(h * 30);
      const v = a * this.ray[c * cols + x] * (c ? .6 : 1) * 2.4;
      if (v < .01) continue;
      grad2(h);
      glow(AC, v);
    }
  },
  step(t, dt) {
    const px = M.x / cols - .5; rangeTops(this.L, px); wakeTrail(this.rings, this.hz);
    this.pulses = this.pulses.filter(p => now - p.t < 4);
    if (!this.base || this.base.length !== cols * 2) { this.base = new Float32Array(cols * 2); this.ray = new Float32Array(cols * 2); this.lit = new Float32Array(cols); }
    for (let x = 0; x < cols; x++) {
      const u = x / cols, dx = x - M.x, near = Math.exp(-dx * dx / (2 * 18 * 18));
      let pulse = 0; for (const p of this.pulses) { const age = now - p.t, e = Math.abs(x - p.x) - age * 55; pulse += 1.4 * Math.exp(-e * e / 60) * Math.exp(-age * .7); }
      for (let c = 0; c < 2; c++) {
        const ph = c * 2.1;
        this.base[c * cols + x] = rows * (.4 - c * .12 + .07 * Math.sin(u * 4.5 + t * .11 + ph) + .045 * Math.sin(u * 11 - t * .19 + ph) + .02 * Math.sin(u * 27 + t * .5)) - near * rows * .05 * (1 - c * .5);
        const fold = Math.pow(.5 + .5 * Math.sin(u * 34 + t * .45 + Math.sin(u * 6 + t * .17 + ph) * 3), 1.6);
        this.ray[c * cols + x] = (.35 + .65 * vn(x * .32 + t * .7 + c * 50, t * .25)) * fold * (1 + near * .9 + pulse + A);
      }
      this.lit[x] = clamp(this.ray[x] * .6);
    }
    for (let y = 0; y < this.hz; y++) for (let x = 0; x < cols; x++) { this.above(x, y, t); out(y * cols + x); }
    water(this, t, this.hz, [.42, .55, .66], null);
  } }),

scn({ name: 'Pines', gain: 1.6, bg: '#07050c',
  init() {
    this.M2 = 70; const W2 = cols + this.M2;
    this.layers = [0, 1, 2, 3, 4].map(k => ({ m: pines(k + 3, W2, rows * (.5 + k * .1), rows * (.08 + k * .05), rows * (.16 + k * .09), 1.2 - k * .15), depth: .1 + k * .3, k }));
    this.cols = [[176, 120, 150], [120, 82, 120], [74, 54, 88], [36, 34, 52], [12, 16, 18]];
    this.sky = [[28, 26, 66], [92, 56, 108], [214, 116, 112], [252, 182, 116]];
    this.ff = []; for (let i = 0; i < Math.max(30, cols / 4); i++) this.ff.push(this.fly());
  },
  fly() { return { x: Math.random() * cols, y: rows * (.62 + Math.random() * .36), vx: 0, vy: 0, p: Math.random() * 9 }; },
  click(x, y) {
    for (const f of this.ff) { const dx = f.x - x, dy = (f.y - y) * AR, d = Math.hypot(dx, dy) + .1; if (d < 30) { f.vx += dx / d * 45; f.vy += dy / d * 22; } }
    for (let i = 0; i < 12; i++) this.ff.push({ x, y, vx: (Math.random() - .5) * 60, vy: (Math.random() - .5) * 30, p: Math.random() * 9, life: now + 6 });
  },
  step(t, dt) {
    const px = M.x / cols - .5, W2 = cols + this.M2, sunX = cols * (.62 - px * .03), sunY = rows * .5, Rs = cols * .06;
    const offs = this.layers.map(L => clamp(Math.round(this.M2 / 2 + px * L.depth * 24), 0, this.M2 - 1));
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      let k = 4; for (; k >= 0; k--) if (this.layers[k].m[y * W2 + x + offs[k]]) break;
      const fog = clamp(fbm(x / cols * 4.5 - t * .012, y / rows * 9 + t * .004, 3) * 1.7 - .62);
      if (k < 0) {
        grad(this.sky, y / (rows * .62));
        const ds = Math.hypot(x - sunX, (y - sunY) * AR);
        if (ds < Rs) { R = 255; G = 214 - ds / Rs * 40; B = 150 - ds / Rs * 40; }
        else glow([90, 50, 30], Math.max(0, 1 - ds / (Rs * 5)) ** 2);
        tint([200, 150, 170], fog * .3);
      } else {
        const c = this.cols[k]; R = c[0]; G = c[1]; B = c[2];
        const edge = this.layers[k].m[y * W2 + x + offs[k]] === 2;
        if (edge) glow([120, 70, 40], .35 * (1 - k / 5));                     // sunset rim on the tree tops
        shade(.85 + .3 * vn(x * .7, y * .9));
        if (k < 4) tint([196, 148, 166], fog * (.55 - k * .12));
      }
      out(y * cols + x);
    }
    // fireflies drift low among the trees and gather around the pointer
    const damp = Math.pow(.25, dt);
    this.ff = this.ff.filter(f => !f.life || now < f.life);
    for (const f of this.ff) {
      let ax = Math.sin(t * .6 + f.p * 3) * 5, ay = Math.cos(t * .45 + f.p * 5) * 2.5;
      const dx = M.x - f.x, dy = (M.y - f.y) * AR, d = Math.hypot(dx, dy) + .1;
      if (d < 34) { const s = 1 - d / 34; ax += (-dy / d * 14 + dx / d * (d > 7 ? 9 : -6)) * s; ay += (dx / d * 14 + dy / d * (d > 7 ? 9 : -6)) * s / AR; }
      f.vx = (f.vx + ax * dt * 3) * damp; f.vy = (f.vy + ay * dt * 3) * damp;
      f.x += f.vx * dt; f.y += f.vy * dt;
      if (f.x < -2) f.x = cols + 1; else if (f.x > cols + 2) f.x = -1;
      f.y = clamp(f.y, rows * .35, rows - 1);
      const b = .5 + .5 * Math.sin(t * 2.6 + f.p * 4); if (b < .15) continue;
      dot(f.x, f.y, [230, 255, 120], b * 1.1, cc(b > .7 ? '*' : '+'));
      dot(f.x - 1, f.y, [120, 160, 40], b * .35); dot(f.x + 1, f.y, [120, 160, 40], b * .35);
    }
  } }),

scn({ name: 'Meadow', gain: 1.0, bg: '#0b1420',
  init() {
    this.gusts = []; this.leaves = [];
    this.tree = { x: cols * .2, y: rows * .4, r: rows * .2 }; this.blobs = [];
    for (let i = 0; i < 9; i++) { const a = i / 9 * Math.PI * 2; this.blobs.push({ x: Math.cos(a) * .55 * (.6 + Math.random() * .5), y: Math.sin(a) * .4 * (.6 + Math.random() * .5) - .1, r: .45 + Math.random() * .25 }); }
    this.blobs.push({ x: 0, y: -.05, r: .7 });
  },
  click(x, y) {
    this.gusts.push({ x, t: now });
    for (let i = 0; i < 26; i++) this.leaves.push({ x: this.tree.x + (Math.random() - .5) * this.tree.r * AR * 1.4, y: this.tree.y + (Math.random() - .7) * this.tree.r, vx: (x < this.tree.x ? 1 : -1) * (10 + Math.random() * 25), vy: -Math.random() * 6, p: Math.random() * 9, t: now });
  },
  hill(k, x, t) { const u = x / cols + (M.x / cols - .5) * (.01 + k * .02); return rows * ([.56, .63, .72][k] + [.05, .06, .05][k] * Math.sin(u * [3.1, 4.7, 2.3][k] + k * 1.7) + .03 * Math.sin(u * 9 + k)); },
  step(t, dt) {
    this.gusts = this.gusts.filter(g => now - g.t < 5);
    const tr = this.tree, wind = .25 * Math.sin(t * .6) + .15 * Math.sin(t * 1.7) + A;
    const gust = x => { let g = 0; for (const q of this.gusts) { const age = now - q.t, e = Math.abs(x - q.x) - age * 45; g += Math.sign(x - q.x || 1) * 2.2 * Math.exp(-e * e / 90) * Math.exp(-age * .5); } return g; };
    const H = [0, 1, 2].map(k => { const a = new Float32Array(cols); for (let x = 0; x < cols; x++) a[x] = this.hill(k, x, t); return a; });
    const hillCol = [[[80, 136, 140], [60, 110, 116]], [[84, 160, 74], [50, 120, 52]], [[96, 170, 52], [44, 110, 30]]];
    const grassTop = x => rows * .84 + Math.sin(x * .05) * 1.5;
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const i = y * cols + x, u = x / cols, v = y / rows;
      let ch = 0;
      if (y >= grassTop(x)) {                                   // grass bends with the wind and away from the pointer
        const dx = x - M.x, dy = (y - M.y) * AR, d2 = dx * dx + dy * dy;
        const bend = Math.sin(x * .31 + t * 2.1) * .55 + Math.sin(x * .07 - t * .9) * .5 + wind + gust(x) + Math.sign(dx || 1) * 2.4 * Math.exp(-d2 / 140);
        const g = (y - grassTop(x)) / (rows * .16);
        grad([[132, 182, 70], [54, 104, 36]], g); shade(.8 + .35 * hsh(x, y));
        if (hsh(x * 3, y * 5) > .985) { const fl = [[250, 245, 230], [250, 214, 90], [190, 150, 240]][(hsh(x, y * 2) * 3) | 0]; R = fl[0]; G = fl[1]; B = fl[2]; ch = cc('*'); }
        else ch = dirChar(clamp(bend, -2, 2), -1.2);
      } else {
        let k = 2; for (; k >= 0; k--) if (y >= H[k][x]) break;
        if (k >= 0) {
          grad(hillCol[k], (y - H[k][x]) / (rows * .2));
          if (k === 1) shade(.9 + .14 * Math.sin(x * .35 + y * 2.2));          // fields
          shade(.88 + .2 * vn(x * .4, y * .8));
          tint([120, 160, 190], [.22, .06, 0][k]);
        } else {
          grad([[30, 66, 140], [62, 112, 176], [126, 168, 204]], v / .62);
          const sh = u * 3.4 - t * .007, c = fbm(sh, v * 7, 4), shape = c + .12 - Math.abs(v - .2) * 1.6, cl = clamp((shape - .56) * 5);
          if (cl > 0) { const c2 = fbm(sh, (v + .035) * 7, 4), lit = clamp((c - c2) * 7 + .55); grad([[150, 162, 190], [250, 250, 252]], lit); const r0 = R, g0 = G, b0 = B; grad([[30, 66, 140], [62, 112, 176], [126, 168, 204]], v / .62); tint([r0, g0, b0], cl); }
        }
      }
      // the tree
      const tx = (x - tr.x) / (tr.r * AR), ty = (y - tr.y) / tr.r;
      if (Math.abs(tx) < 1.3 && ty > -1.2 && ty < 2.4) {
        if (ty > .2 && Math.abs(tx + (ty - .2) * .05) < .06 + Math.max(0, ty - 1.6) * .08 && y < H[2][x] + 2) { R = 58; G = 42; B = 30; shade(.8 + .3 * hsh(x, y)); ch = cc(ty > 1.7 ? '/' : '|'); }
        else if (ty < .9) {
          const rx = tx + (wind + gust(x)) * .03 * (1 - ty), dxp = x - M.x, dyp = (y - M.y) * AR, near = Math.exp(-(dxp * dxp + dyp * dyp) / 200);
          let f = 0; for (const b of this.blobs) { const ex = rx - b.x, ey = ty - b.y; f += b.r * b.r / (ex * ex + ey * ey + .001); }
          const n = fbm(x * .25 + t * .4 * (1 + near * 3), y * .5, 3);
          if (f + (n - .5) * 3 > 5.5) { const lit = clamp(.6 - tx * .4 - ty * .5 + (n - .5)); grad([[10, 30, 12], [36, 80, 26], [110, 150, 50]], lit); ch = 0; }
        }
      }
      out(i, ch);
    }
    this.leaves = this.leaves.filter(l => now - l.t < 6 && l.x > -3 && l.x < cols + 3);
    for (const l of this.leaves) { l.vx += (wind + gust(l.x)) * dt * 6; l.vy += (Math.sin(t * 3 + l.p) * 4 + 3) * dt; l.x += l.vx * dt; l.y += l.vy * dt; dot(l.x, l.y, [120, 170, 50], .9, cc(Math.sin(t * 6 + l.p) > 0 ? '~' : '\'')); }
  } }),

scn({ name: 'Ocean', gain: 1.1, bg: '#0a0610',
  init() { this.hz = Math.round(rows * .47); this.sunX = cols * .5; this.spray = []; this.surge = []; this.gulls = []; this.nextGull = now + 1; },
  click(x, y) {
    if (y > this.hz) { this.surge.push({ t: now, x }); for (let i = 0; i < 40; i++) this.spray.push({ x, y, vx: (Math.random() - .5) * 40, vy: -8 - Math.random() * 18, t: now }); }
    else for (let i = 0; i < 3; i++) this.gulls.push({ x: x + i * 2, y: y + i * .5, v: (Math.random() < .5 ? -1 : 1) * (8 + Math.random() * 4), vy: -1, p: Math.random() * 6 });
  },
  step(t, dt) {
    const hz = this.hz; this.sunX += (M.x - this.sunX) * Math.min(1, dt * .6);
    const sunY = rows * .39, Rs = cols * .045, shore = new Float32Array(cols);
    this.surge = this.surge.filter(s => now - s.t < 4);
    for (let x = 0; x < cols; x++) { let su = 0; for (const s of this.surge) { const age = now - s.t; su += Math.sin(Math.min(Math.PI, age * 1.3)) * Math.exp(-Math.pow((x - s.x) / 40, 2)) * .06; }
      shore[x] = rows * (.8 + .025 * Math.sin(x / cols * 5 + t * .3) + .03 * Math.sin(t * .7 - x / cols * 2) + su); }
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const i = y * cols + x, u = x / cols; let ch = 0;
      if (y < hz) {
        grad([[34, 34, 86], [118, 62, 118], [232, 110, 104], [255, 178, 96]], y / hz);
        const ds = Math.hypot(x - this.sunX, (y - sunY) * AR);
        if (ds < Rs) { R = 255; G = 236 - ds / Rs * 50; B = 170 - ds / Rs * 70; }
        else glow([120, 70, 30], Math.max(0, 1 - ds / (Rs * 6)) ** 2 * 1.1);
        const cl = clamp((fbm(u * 4 + t * .01, y / rows * 14, 3) - .52) * 3);
        if (cl > 0) tint([255, 150, 120], cl * .6 * (1 - y / hz * .4));
      } else if (y < shore[x]) {
        const d = (y - hz) / (shore[x] - hz), ph = Math.pow(d, .55) * 9 - t * .32 + .05 * Math.sin(u * 7 + t * .2) + .03 * Math.sin(u * 19);
        const fr = ph - Math.floor(ph), crest = Math.exp(-fr * fr * 60) + Math.exp(-(1 - fr) * (1 - fr) * 60) * .5;
        grad([[60, 50, 110], [34, 80, 120], [40, 120, 140]], d);
        const sg = 1 + d * 14, gx = x - this.sunX, g = Math.exp(-gx * gx / (2 * sg * sg));
        glow([255, 190, 110], g * (.25 + crest * .9 + .3 * Math.sin(x * 1.3 + y * 2.1 + t * 5)));
        glow([200, 220, 230], crest * d * d * .9);
        ch = crest > .6 ? cc(d > .7 ? '~' : '-') : 0;
        if (shore[x] - y < 1.6) { R = G = B = 235; ch = cc('~'); }
      } else {
        const wet = clamp(1 - (y - shore[x]) / (rows * .06));
        grad([[212, 156, 118], [168, 118, 92]], (y - shore[x]) / (rows * .2)); shade(.85 + .25 * vn(x * .6, y * 1.2));
        tint([120, 80, 100], wet * .55);
        if (wet > 0) { const gx = x - this.sunX; glow([255, 170, 90], wet * .5 * Math.exp(-gx * gx / 400)); }
      }
      out(i, ch);
    }
    // spray and gulls
    this.spray = this.spray.filter(s => now - s.t < 2);
    for (const s of this.spray) { s.vy += 30 * dt; s.x += s.vx * dt; s.y += s.vy * dt / AR; dot(s.x, s.y, [230, 240, 250], 1 - (now - s.t) / 2, cc('.')); }
    if (now > this.nextGull) { this.nextGull = now + 4 + Math.random() * 7; this.gulls.push({ x: -2, y: rows * (.1 + Math.random() * .2), v: 6 + Math.random() * 4, vy: 0, p: Math.random() * 6 }); }
    this.gulls = this.gulls.filter(b => b.x > -10 && b.x < cols + 10 && b.y > -5);
    for (const b of this.gulls) {
      const dx = b.x - M.x, dy = (b.y - M.y) * AR, d = Math.hypot(dx, dy);
      if (d < 12) { b.vy -= (12 - d) * dt * 2; b.v += Math.sign(dx || 1) * (12 - d) * dt; }
      b.x += b.v * dt; b.y += b.vy * dt; b.vy *= Math.pow(.3, dt);
      dot(b.x, b.y, [40, 20, 40], -.6, cc(Math.sin(t * 8 + b.p) > 0 ? 'v' : '-'));
    }
  } }),

scn({ name: 'Dunes', gain: 2.4, bg: '#03030a',
  init() { this.met = []; this.grains = []; this.nextMet = now + 3; },
  click(x, y) { shoot(this.met, x, y); shoot(this.met, x + 3, y - 1); },
  top(k, x) {
    const u = x / cols + (M.x / cols - .5) * (.01 + k * .025), fr = [2.2, 3.4, 4.6, 2.8][k], s = u * fr + .35 * Math.sin(u * fr * .7 + k * 3) + k * .37;
    const tri = 1 - Math.abs((((s % 1) + 1) % 1) * 2 - 1);
    return rows * ([.55, .63, .72, .84][k] - [.08, .09, .1, .1][k] * Math.pow(tri, 1.6));
  },
  step(t, dt) {
    const light = clamp((M.x / cols - .5) * 2.4, -1, 1) || .5, T = [0, 1, 2, 3].map(k => { const a = new Float32Array(cols + 1); for (let x = 0; x <= cols; x++) a[x] = this.top(k, x); return a; });
    const sand = [[[118, 92, 128], [54, 42, 76]], [[148, 112, 132], [66, 50, 82]], [[176, 132, 136], [74, 54, 84]], [[204, 154, 140], [84, 60, 86]]];
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const i = y * cols + x, u = x / cols, v = y / rows;
      let k = 3; for (; k >= 0; k--) if (y >= T[k][x]) break;
      if (k < 0) {
        grad([[3, 4, 16], [10, 12, 38], [44, 32, 64]], v / .6);
        // the milky way: a dusty band across the sky with dark lanes
        const dl = (v - (.12 + u * .32)), band = Math.exp(-dl * dl / .012), dust = fbm(u * 6, v * 9, 4), lanes = fbm(u * 11 + 5, v * 15, 3);
        glow([120, 110, 150], band * clamp(dust * 1.3 - .3) * (1 - clamp((lanes - .5) * 3)) * .9);
        const s = star(x, y, t, .975 - band * .04); if (s > 0) glow([220, 220, 255], s);
      } else {
        const sl = T[k][x + 1] - T[k][Math.max(0, x - 1)], lit = clamp(.5 + sl * light * .9);
        grad(sand[k], 1 - lit); shade(.9 + .15 * Math.sin(x * .5 + y * 1.6 + k));      // ripples in the sand
        tint([40, 30, 66], (3 - k) * .14);
      }
      out(i);
    }
    // wind lifts sand off the crests, more where the pointer passes
    if (Math.random() < dt * (6 + M.speed * .3)) { const k = (Math.random() * 4) | 0, x = Math.random() * cols; this.grains.push({ x, y: this.top(k, x) - .5, vx: 6 + Math.random() * 8, t: now }); }
    this.grains = this.grains.filter(g => now - g.t < 2.5);
    for (const g of this.grains) { g.x += g.vx * dt; g.y -= dt * .6; dot(g.x, g.y, [200, 160, 150], .5 * (1 - (now - g.t) / 2.5), cc('.')); }
    if (now > this.nextMet) { this.nextMet = now + 5 + Math.random() * 9; shoot(this.met, Math.random() * cols, Math.random() * rows * .3); }
    this.met = meteors(this.met, dt);
  } }),

scn({ name: 'Snowfall', gain: 1.35, bg: '#05070f',
  init() {
    this.M2 = 60; const W2 = cols + this.M2;
    this.L = ranges([
      { seed: 21.7, base: .5, amp: .3, f: 3.5, depth: .2, rock: [[96, 108, 146], [44, 52, 86]], snow: [222, 230, 246], line: .45, haze: [86, 96, 136], hz: .35 },
      { seed: 6.6, base: .6, amp: .14, f: 6, depth: .45, rock: [[66, 78, 110], [30, 38, 62]], snow: [200, 210, 232], line: .4, haze: [60, 70, 106], hz: .2 }]);
    this.trees = [pines(9, W2, rows * .78, rows * .14, rows * .3, 1.6), pines(4, W2, rows * .93, rows * .22, rows * .42, 2.2)];
    this.flakes = []; for (let i = 0; i < cols * rows / 28; i++) this.flakes.push(this.flake(true));
    this.cabin = { x: Math.round(cols * .64), y: Math.round(rows * .78), w: Math.max(8, Math.round(cols * .045)) };
  },
  flake(first) { const z = Math.random(); return { x: Math.random() * cols, y: first ? Math.random() * rows : -1, z, vx: 0, vy: 0, p: Math.random() * 9 }; },
  click(x, y) { for (const f of this.flakes) { const dx = f.x - x, dy = (f.y - y) * AR, d = Math.hypot(dx, dy) + .1; if (d < 22) { f.vx += dx / d * 30 * (1 - d / 22); f.vy += dy / d * 15 * (1 - d / 22); } } },
  step(t, dt) {
    const px = M.x / cols - .5, W2 = cols + this.M2; rangeTops(this.L, px);
    const o = [clamp(Math.round(this.M2 / 2 + px * 10), 0, this.M2 - 1), clamp(Math.round(this.M2 / 2 + px * 22), 0, this.M2 - 1)];
    const cb = this.cabin, roof = cb.w * .6 / AR;
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const i = y * cols + x; let ch = 0;
      const t1 = this.trees[1][y * W2 + x + o[1]], t0 = this.trees[0][y * W2 + x + o[0]];
      if (t1) { if (t1 === 2 || y > rows * .93) { R = 214; G = 222; B = 240; } else { R = 18; G = 30; B = 36; } shade(.85 + .25 * hsh(x, y)); }
      else if (Math.abs(x - cb.x) <= cb.w / 2 + (y - (cb.y - 3 - roof)) * AR * .6 && y >= cb.y - 3 - roof && y < cb.y - 3 && Math.abs(x - cb.x) < cb.w / 2 + 2) { R = 226; G = 232; B = 246; ch = y === Math.ceil(cb.y - 3 - roof) ? cc('^') : 0; }   // snowy roof
      else if (Math.abs(x - cb.x) <= cb.w / 2 && y >= cb.y - 3 && y <= cb.y) {
        const win = Math.abs(x - cb.x - 1) <= 1 && y === cb.y - 2;
        if (win) { const fl = .85 + .15 * Math.sin(t * 9) * Math.sin(t * 3.3); R = 255 * fl; G = 196 * fl; B = 100 * fl; ch = cc('#'); }
        else { R = 70; G = 46; B = 36; ch = cc(y % 2 ? '=' : '-'); }
      }
      else if (t0) { if (t0 === 2 || y > rows * .78) { R = 186; G = 196; B = 222; } else { R = 26; G = 40; B = 52; } tint([86, 96, 136], .25); }
      else if (!rangeAt(this.L, x, y, .5)) { grad([[16, 22, 50], [52, 64, 108], [128, 138, 176]], y / (rows * .6)); const s = star(x, y, t, .99); if (s > 0) glow([200, 210, 255], s * .5); }
      // warm light from the window on the snow
      const lx = x - cb.x, ly = (y - cb.y) * AR; if (y > cb.y && !t1) { const l = Math.exp(-(lx * lx + ly * ly) / (cb.w * cb.w * 1.2)); glow([110, 70, 20], l * .6); }
      out(i, ch);
    }
    // snow: three depths, swirling around the pointer
    const damp = Math.pow(.3, dt);
    for (let j = 0; j < this.flakes.length; j++) {
      const f = this.flakes[j], sp = 2 + f.z * 7;
      let ax = Math.sin(t * .5 + f.p) * 1.5 + Math.sin(t * .13) * 2, ay = 0;
      const dx = f.x - M.x, dy = (f.y - M.y) * AR, d = Math.hypot(dx, dy) + .1;
      if (d < 20) { const s = (1 - d / 20) * 26; ax += (-dy / d + dx / d * .3) * s; ay += (dx / d + dy / d * .3) * s / AR; }
      f.vx = (f.vx + ax * dt) * damp; f.vy = (f.vy + ay * dt) * damp;
      f.x += (f.vx + Math.sin(t + f.p) * .6) * dt; f.y += (sp + f.vy) * dt / AR * 1.6;
      if (f.y > rows + 1 || f.x < -3 || f.x > cols + 3) { this.flakes[j] = this.flake(false); continue; }
      dot(f.x, f.y, [235, 240, 255], .35 + f.z * .7, cc(f.z > .75 ? '*' : f.z > .4 ? '+' : '.'));
    }
  } }),
);
// aurora colours by height above the lower edge: green, teal, then violet
const AC = [0, 0, 0], AST = [[60, 255, 140], [40, 210, 170], [90, 100, 220], [190, 70, 200]];
function grad2(h) { const t = clamp(h * 1.3) * (AST.length - 1), k = Math.min(AST.length - 2, t | 0), f = t - k, a = AST[k], b = AST[k + 1]; for (let j = 0; j < 3; j++) AC[j] = a[j] + (b[j] - a[j]) * f; }

// ---------- your own pictures and videos in characters. From here to "end of pictures" the app and the wallpaper have the same code ----------
const TINTS = { green: [[0, 40, 15], [40, 200, 90], [210, 255, 220]], amber: [[40, 15, 0], [230, 140, 20], [255, 235, 180]],
  ice: [[5, 20, 45], [70, 150, 230], [230, 245, 255]], mono: [[30, 30, 30], [150, 150, 150], [250, 250, 250]], sunset: [[40, 5, 60], [230, 70, 110], [255, 220, 140]] };
const UNIT = 7.2, WAVES = 32;   // waves are measured in widths of a 12 px character, so they look the same at every size
const picture = { name: 'Media', bg: '#000', rgb: true, a: null, err: '', want: 0, tint: null, lut: null, gl: undefined, trail: [],
  init() { this.trail.length = 0; this.shown = ''; if (this.load) this.load(); },
  async decode(a) {
    const s = atob(a.data), bin = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) bin[i] = s.charCodeAt(i);
    const out = new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream('deflate')));
    this.px = new Uint8Array(await out.arrayBuffer()); this.a = a; this.small = null; this.shown = '';
  },
  setTint(name) {
    const c = this.tint = TINTS[name] || null; this.shown = '';
    this.lut = c && Array.from({ length: 256 }, (_, i) => { const t = i / 255 * 2, k = Math.min(1, t | 0), f = t - k; return k12(...c[k].map((v, j) => Math.round(v + (c[k + 1][j] - v) * f))); });
  },
  fine() { if (this.gl === undefined) this.gl = glPicture(); return !!this.gl; },
  // the chosen character size, or one that goes with the number of characters the picture was made with
  charSize() { const a = this.a, z = this.want || (a ? Math.round(clamp(W / ((a.view || a.cols) * .6), 6, 40)) : 14); return this.fine() ? z : Math.max(6, Math.round(z)); },
  // the pointer drags through the picture like water, and a click sends out a ring: [x, y, radius, strength, width, light]
  waves() {
    const u = cw / UNIT, v = ch / UNIT, tr = this.trail, out = [];
    if (M.speed * u > 3 && !(tr.length && now - tr[tr.length - 1].t < .08)) tr.push({ x: M.x, y: M.y, t: now });
    while (tr.length && now - tr[0].t > 1.6) tr.shift();
    for (const r of tr) { const g = now - r.t; out.push([r.x * u, r.y * v, g * 22, 1.4 * Math.exp(-g * 2.2), 10, .06]); }
    for (const r of ripples) { const g = now - r.t; if (g < 2.5) out.push([r.x * u, r.y * v, g * 40, 3 * Math.exp(-g * 1.5), 30, .08]); }
    return out.slice(-WAVES);
  },
  step(t) {
    const a = this.a; if (!a) return;
    // the picture covers the screen; one of its cells is twice as tall as it is wide
    const fr = Math.floor(t * a.fps) % a.frames, at = fr * a.cols * a.rows * 3, w = this.waves(), light = A * .15, gain = a.gain || 1.25;
    const calm = !w.length && light < .004, was = this.shown; this.shown = calm ? 'frame ' + fr : ''; this.fresh = !calm || this.shown !== was;
    if (!this.fresh) return;   // a still picture that nobody touches needs no work
    const s = Math.max(W / a.cols, H / a.rows / 2), pw = a.cols * s, ph = a.rows * 2 * s, map = [UNIT / pw, UNIT / ph, .5 - W / 2 / pw, .5 - H / 2 / ph];
    if (this.fine()) return this.gl.draw({ a, px: this.px, at, w, map, foot: [cw / pw, ch / ph], light, gain, tint: this.tint });
    const p = this.shrink(at), u = cw / UNIT, v = ch / UNIT, lut = this.lut, buf = cbuf;
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const X = x * u, Y = y * v; let sx = X + u / 2, sy = Y + v / 2, boost = 0;
      for (const r of w) { const ex = X - r[0]; if (ex > r[2] + 11 || ex < -r[2] - 11) continue; const ey = Y - r[1], e = Math.hypot(ex, ey) + .001, q = e - r[2]; if (q * q > r[4] * 4) continue; const m = r[3] * Math.exp(-q * q / r[4]); sx += ex / e * m; sy += ey / e * m; boost += m * r[5]; }
      const i = Math.floor((sx * map[0] + map[2]) * p.cols), j = Math.floor((sy * map[1] + map[3]) * p.rows); if (i < 0 || j < 0 || i >= p.cols || j >= p.rows) continue;
      const k = p.at + (j * p.cols + i) * 3, r = p.px[k], g = p.px[k + 1], b = p.px[k + 2], L = (.299 * r + .587 * g + .114 * b) / 255 + boost + light; if (L < .07) continue;
      const n = y * cols + x, m = gain * (1 + boost * 2); chars[n] = rc(Math.min(1, L)); buf[n] = (lut ? lut[clamp(L * 255 | 0, 0, 255)] : k12(r * m, g * m, b * m)) + 1;
    }
  },
  // without the graphics card: a detailed still picture, averaged down to about one cell per character
  shrink(at) {
    const a = this.a, k = a.frames > 1 ? 1 : Math.floor(a.cols / cols); if (k < 2) return { px: this.px, cols: a.cols, rows: a.rows, at };
    if (this.small && this.small.k === k) return this.small;
    const c = Math.floor(a.cols / k), r = Math.floor(a.rows / k), px = new Uint8Array(c * r * 3);
    for (let y = 0; y < r; y++) for (let x = 0; x < c; x++) for (let j = 0; j < 3; j++) { let v = 0; for (let n = 0; n < k; n++) for (let m = 0; m < k; m++) v += this.px[((y * k + n) * a.cols + x * k + m) * 3 + j]; px[(y * c + x) * 3 + j] = v / k / k; }
    return this.small = { px, cols: c, rows: r, at: 0, k };
  },
  draw() {
    if (this.a && !this.fresh) return;
    if (this.a && this.fine()) { if (!this.direct) { ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(this.gl.canvas, 0, 0); ctx.restore(); } return; }
    drawRGB(this.bg);
    if (!this.a) { ctx.fillStyle = '#888'; ctx.fillText(this.err || 'loading…', 20, 20); }
  } };

// Small characters are hundreds of thousands, too many to write one by one in every frame. The graphics card does it
// in two steps: first one point for every character (its colour, and which character), then the characters themselves.
function glPicture() {
  const cv2 = document.createElement('canvas'), gl = cv2.getContext('webgl2', { alpha: false, antialias: false, depth: false, failIfMajorPerformanceCaveat: true });
  if (!gl) return null;
  const build = src => {
    const p = gl.createProgram(), at = {};
    for (const [type, text] of [[gl.VERTEX_SHADER, `void main() { gl_Position = vec4(vec2((gl_VertexID << 1) & 2, gl_VertexID & 2) * 2. - 1., 0, 1); }`], [gl.FRAGMENT_SHADER, src]]) { const s = gl.createShader(type); gl.shaderSource(s, '#version 300 es\nprecision highp float; precision highp int;\n' + text); gl.compileShader(s); gl.attachShader(p, s); }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return { p, u: n => n in at ? at[n] : at[n] = gl.getUniformLocation(p, n) };
  };
  const texture = (unit, min, mag) => { const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, min], [gl.TEXTURE_MAG_FILTER, mag], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); return t; };
  let cells, glyphs;
  try {
    cells = build(`
      uniform sampler2D pic; uniform vec4 wave[${WAVES}]; uniform vec2 look[${WAVES}]; uniform int waves; uniform vec2 cell, foot; uniform vec4 map;
      uniform float lod, gain, light; uniform bool tinted; uniform vec3 tint[3]; out vec4 o;
      void main() {
        vec2 p = floor(gl_FragCoord.xy) * cell, s = p + cell * .5; float boost = 0.;
        for (int i = 0; i < waves; i++) { vec2 d = p - wave[i].xy; float e = length(d) + .001, q = e - wave[i].z, m = wave[i].w * exp(-q * q / look[i].x); s += d / e * m; boost += m * look[i].y; }
        vec2 uv = s * map.xy + map.zw; vec3 c = vec3(0);
        for (int y = 0; y < 4; y++) for (int x = 0; x < 4; x++) c += textureLod(pic, uv + ((vec2(x, y) + .5) * .25 - .5) * foot, lod).rgb;
        c /= 16.; float L = dot(c, vec3(.299, .587, .114)) + boost + light; if (L < .07) { o = vec4(0); return; }
        float n = min(9., floor(L * 10.)), t = clamp(L, 0., 1.) * 2.;
        o = vec4(tinted ? t < 1. ? mix(tint[0], tint[1], t) : mix(tint[1], tint[2], t - 1.) : min(c * gain * (1. + boost * 2.), 1.), n / 9.);
      }`);
    glyphs = build(`
      uniform sampler2D grid, atlas; uniform ivec2 cell; uniform int high; out vec4 o;
      void main() {
        ivec2 f = ivec2(gl_FragCoord.xy); f.y = high - 1 - f.y; ivec2 c = f / cell, g = f - c * cell; vec4 t = texelFetch(grid, c, 0);
        o = vec4(t.rgb * texelFetch(atlas, ivec2(int(t.a * 9. + .5) * cell.x + g.x, g.y), 0).r, 1);
      }`);
  } catch (e) { console.warn('characters without the graphics card: ' + e.message); return null; }
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.bindVertexArray(gl.createVertexArray());
  texture(0, gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR); const grid = texture(1, gl.NEAREST, gl.NEAREST), buffer = gl.createFramebuffer(); texture(2, gl.NEAREST, gl.NEAREST);
  gl.useProgram(glyphs.p); gl.uniform1i(glyphs.u('grid'), 1); gl.uniform1i(glyphs.u('atlas'), 2);
  let from, at = -1, size = '', type = '';
  // the ten characters next to each other; drawn large and averaged down, so they stay even at 4 px.
  // The strokes of small ones are thinner than a pixel; averaged as light (the power) they stay as bright as large ones
  const atlas = (fs, w, h) => {
    const k = Math.max(1, Math.ceil(30 / fs)), light = clamp((fs - 6) / 10, 0, 1) * .55 + .45, c = document.createElement('canvas'); c.width = 10 * w * k; c.height = h * k; const g = c.getContext('2d', { willReadFrequently: true });
    g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#fff'; g.font = `${fs * k}px ui-monospace,"DejaVu Sans Mono",Menlo,Consolas,monospace`; g.textBaseline = 'top'; const wide = g.measureText('M').width;
    RAMP.forEach((r, i) => { g.save(); g.beginPath(); g.rect(i * w * k, 0, w * k, h * k); g.clip(); g.translate(i * w * k, 0); g.scale(w * k / wide, 1); g.fillText(S(r), 0, 0); g.restore(); });
    const d = g.getImageData(0, 0, c.width, c.height).data, out = new Uint8Array(10 * w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < 10 * w; x++) { let v = 0; for (let n = 0; n < k; n++) for (let m = 0; m < k; m++) v += d[((y * k + n) * c.width + x * k + m) * 4]; out[y * 10 * w + x] = 255 * (v / k / k / 255) ** light; }
    return out;
  };
  cv2.addEventListener('webglcontextlost', e => { e.preventDefault(); picture.gl = null; }); cv2.addEventListener('webglcontextrestored', () => { picture.gl = undefined; });
  return { canvas: cv2, draw(q) {
    const d = cv.width / W, w = Math.round(cw * d), h = Math.round(ch * d), a = q.a;
    if (cv2.width !== cv.width || cv2.height !== cv.height) { cv2.width = cv.width; cv2.height = cv.height; }
    if (from !== q.px || at !== q.at) {
      gl.activeTexture(gl.TEXTURE0); const part = q.px.subarray(q.at, q.at + a.cols * a.rows * 3);
      if (from !== q.px) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, a.cols, a.rows, 0, gl.RGB, gl.UNSIGNED_BYTE, part); else gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, a.cols, a.rows, gl.RGB, gl.UNSIGNED_BYTE, part);
      gl.generateMipmap(gl.TEXTURE_2D); from = q.px; at = q.at;
    }
    if (size !== cols + ',' + rows) { size = cols + ',' + rows; gl.activeTexture(gl.TEXTURE1); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, cols, rows, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); gl.bindFramebuffer(gl.FRAMEBUFFER, buffer); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, grid, 0); }
    if (type !== [FS, w, h].join()) { type = [FS, w, h].join(); gl.activeTexture(gl.TEXTURE2); gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 10 * w, h, 0, gl.RED, gl.UNSIGNED_BYTE, atlas(FS * d, w, h)); }
    let u = cells.u; gl.useProgram(cells.p); gl.bindFramebuffer(gl.FRAMEBUFFER, buffer); gl.viewport(0, 0, cols, rows);
    gl.uniform1i(u('waves'), q.w.length); if (q.w.length) { gl.uniform4fv(u('wave'), q.w.flatMap(r => r.slice(0, 4))); gl.uniform2fv(u('look'), q.w.flatMap(r => r.slice(4))); }
    gl.uniform2f(u('cell'), cw / UNIT, ch / UNIT); gl.uniform2fv(u('foot'), q.foot); gl.uniform4fv(u('map'), q.map); gl.uniform1f(u('lod'), Math.max(0, Math.log2(Math.max(q.foot[0] * a.cols, q.foot[1] * a.rows) / 4)));
    gl.uniform1f(u('gain'), q.gain); gl.uniform1f(u('light'), q.light); gl.uniform1i(u('tinted'), q.tint ? 1 : 0); if (q.tint) gl.uniform3fv(u('tint'), q.tint.flat().map(v => v / 255));
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    u = glyphs.u; gl.useProgram(glyphs.p); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, cv2.width, cv2.height); gl.uniform2i(u('cell'), w, h); gl.uniform1i(u('high'), cv2.height); gl.drawArrays(gl.TRIANGLES, 0, 3);
  } };
}
// ---------- end of pictures ----------
scenes.push(picture);

function draw(s) {
  if (s.draw) return s.draw();
  if (s.rgb) return drawRGB(s.bg);
  ctx.fillStyle = s.bg; ctx.fillRect(0, 0, W, H);
  const pal = s.pal, L = pal.length, cnt = new Int32Array(L + 1);
  for (let i = 0; i < N; i++) cnt[lvl[i] + 1]++;
  for (let l = 1; l <= L; l++) cnt[l] += cnt[l - 1];
  const pos = cnt.slice();
  for (let i = 0; i < N; i++) { const l = lvl[i]; if (l) order[pos[l]++] = i; }
  for (let l = 1; l < L; l++) {
    const a = cnt[l], b = cnt[l + 1]; if (a === b) continue;
    ctx.fillStyle = pal[l];
    for (let j = a; j < b; j++) { const i = order[j]; ctx.fillText(S(chars[i]), (i % cols) * cw, ((i / cols) | 0) * ch); }
  }
}


let cur = 0, last = 0;
const api = { bg: () => scenes[cur].bg, set(name) { cur = Math.max(0, scenes.findIndex(s => s.name.toLowerCase() === name)); ripples.length = 0 }, size(v) { FS0 = v }, sound(v) { A = Math.max(A, v) },
  media(a) { picture.a = null; api.set('media'); return picture.decode(a) }, tint(name) { picture.setTint(name) }, charSize(v) { picture.want = v },
  pointer(x, y) { M.tx = x * cols; M.ty = y * rows; M.last = now; M.inside = true }, leave() { M.inside = false; M.last = now - 1 }, click(x, y) { click(x * cols, y * rows) },
  frame(ms) { const t = ms / 1000, dt = Math.min(.05, t - last || .016); last = t; now = t; const idle = M.last < 0 || t - M.last > (M.inside ? 90 : 3);
    if (idle) { M.tx = cols * (.5 + .32 * Math.sin(t * .21) + .08 * Math.sin(t * .67)); M.ty = rows * (.45 + .28 * Math.sin(t * .29 + 1.3)); if (!opt.still && Math.random() < dt / 6) click(Math.random() * cols, Math.random() * rows) }
    const k = idle ? .03 : .25, ox = M.x, oy = M.y; M.x += (M.tx - M.x) * k; M.y += (M.ty - M.y) * k; M.speed += (Math.hypot(M.x - ox, (M.y - oy) * AR) / dt - M.speed) * .2; A *= .92
    const s = scenes[cur], fit = s === picture && s.fine(), want = s === picture ? s.charSize() : s.fs ? Math.max(opt.min || 6, Math.round(FS0 * s.fs)) : FS0; if (want !== FS || fit !== fitted) { FS = want; fitted = fit; resize() } if (!s.ready) { s.init(); s.ready = true }
    lvl.fill(0); if (s.rgb) { cbuf.fill(0); GAIN = s.gain || 1.6 } s.step(t, dt); draw(s); while (ripples.length && now - ripples[0].t > 4) ripples.shift() } }
resize(); return api
}
