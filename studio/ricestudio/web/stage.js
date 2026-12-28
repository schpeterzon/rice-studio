// The stage: one picture with an orbit around it, in a field of halftone light that takes its colour from the wallpaper.
// Every view says where the picture and the orbit belong; the stage moves there.
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches
const ease = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2, easeOut = t => 1 - (1 - t) ** 3
const Stage = {
  cv: null, W: 0, H: 0, pic: null, to: null, t0: 0, dur: 0, bmp: null, old: null, wipe: 1, dirty: true, tint: null, oldTint: null, moon: null, kind: "pic",
  orbit: null, orbitTo: null, orbitFrom: null, ring: "#ff6b4a", ringOld: "#ff6b4a", hooks: [], progress: null, dash: 0,
  init(cv) { this.cv = cv; const loop = now => { this.frame(now); requestAnimationFrame(loop) }; requestAnimationFrame(loop) },
  // where the picture goes: {x,y,w,h,r,a}; orbit: {cx,cy,rx,ry,tilt,a}
  place(rect, orbit, instant) {
    if (!this.pic || instant || REDUCED) { this.pic = { ...rect }; this.orbit = { ...orbit }; this.to = null } else { this.from = { ...this.pic }; this.orbitFrom = { ...this.orbit }; this.to = rect; this.orbitTo = orbit; this.t0 = performance.now(); this.dur = 520 }
    this.dirty = true
  },
  // a new picture grows out of dots, starting where the click was
  show(paint, { tint, ring, at, instant } = {}) {
    if (this.bmp && !instant && !REDUCED) { this.old = this.bmp; this.oldTint = this.tint; this.ringOld = this.ring; this.wipe = 0; this.w0 = performance.now(); this.at = at || null } else { this.old = null; this.wipe = 1 }
    this.paint = paint; this.bmp = null; this.tint = tint || this.tint; this.ring = ring || this.ring; this.render(); this.dirty = true
  },
  render() { const r = this.to || this.pic; if (!r || !this.paint) return; const d = Math.min(2.5, devicePixelRatio || 1), w = Math.round(r.w * d), h = Math.round(r.h * d), b = this.bmp && this.bmp !== this.old && this.bmp.width === w && this.bmp.height === h ? this.bmp : canvas(w, h), c = b.getContext("2d"); c.setTransform(1, 0, 0, 1, 0, 0); this.hit = this.paint(c, w, h) || this.hit; this.bmp = b; this.dirty = true },
  unfreeze() { this.dirty = true },
  frame(now) {
    if (S.all) return
    let busy = false
    if (this.to) { const k = clamp((now - this.t0) / this.dur), e = ease(k); for (const f of ["x", "y", "w", "h", "r", "a"]) this.pic[f] = this.from[f] + (this.to[f] - this.from[f]) * e; for (const f of ["cx", "cy", "rx", "ry", "tilt", "a"]) this.orbit[f] = this.orbitFrom[f] + (this.orbitTo[f] - this.orbitFrom[f]) * e; if (k >= 1) this.to = null; busy = true }
    if (this.wipe < 1) { this.wipe = clamp((now - this.w0) / 760); if (this.wipe >= 1) this.old = null; busy = true }
    if (this.live) { this.live(now); busy = true }
    if (this.moonTo != null) { const k = clamp((now - this.m0) / this.mdur); this.moon = this.moonFrom + (this.moonTo - this.moonFrom) * (this.mlin ? k : ease(k)); if (k >= 1) this.moonTo = null; busy = true }
    for (const f of this.hooks) if (f(now)) busy = true
    for (const k in this.layers) { const l = this.layers[k]; if (l.a !== l.to) { const st = REDUCED ? 1 : Math.min(.1, (now - (this.last || now)) / 420); l.a = l.to > l.a ? Math.min(1, l.a + st) : Math.max(0, l.a - st * 1.6); busy = true } }
    this.last = now
    if (busy || this.dirty) { this.dirty = false; this.draw(now) }
  },
  moveMoon(to, dur = 900, lin) { if (this.moon == null || REDUCED) { this.moon = to; this.dirty = true; return } this.moonFrom = this.moon; this.moonTo = to; this.m0 = performance.now(); this.mdur = dur; this.mlin = lin },
  light(c) {
    const p = this.pic, T = this.tint, O = this.oldTint || T; if (!p || !T || p.a < .02) return
    const g = this.pitch || 13, R = Math.min(190, p.w * .3), x0 = Math.max(0, p.x - R), y0 = Math.max(0, p.y - R), x1 = Math.min(this.W, p.x + p.w + R), y1 = Math.min(this.H, p.y + p.h + R), wp = easeOut(this.wipe)
    const ox = ((p.x + p.w / 2) % g + g) % g, oy = ((p.y + p.h / 2) % g + g) % g
    for (let y = Math.ceil((y0 - oy) / g) * g + oy; y < y1; y += g) for (let x = Math.ceil((x0 - ox) / g) * g + ox; x < x1; x += g) {
      const nx = clamp(x, p.x, p.x + p.w), ny = clamp(y, p.y, p.y + p.h), d = Math.hypot(x - nx, y - ny); if (d < 1 || d > R) continue
      const q = (1 - d / R) ** 2.1 * p.a * (S.size==="wide" && x<p.x ? clamp(1 - (p.x-x)/(p.x<640 ? 84 : 145)) : 1); if (q < .02) continue
      const i = (clamp((ny - p.y) / p.h * 18 | 0, 0, 17) * 32 + clamp((nx - p.x) / p.w * 32 | 0, 0, 31)) * 4
      const r = T[i] * wp + O[i] * (1 - wp), G = T[i + 1] * wp + O[i + 1] * (1 - wp), b = T[i + 2] * wp + O[i + 2] * (1 - wp)
      c.fillStyle = `rgba(${r | 0},${G | 0},${b | 0},${.16 + q * .62})`; c.beginPath(); c.arc(x, y, .55 + 2.9 * q, 0, TAU); c.fill()
    }
  },
  ringHalf(c, a, b, front) {
    const o = this.orbit; if (!o || o.a < .01) return; const e = easeOut(this.wipe), col = mix(this.ringOld, this.ring, e), dark = mix(col, "#141a30", .52), pts = ringDots(o.cx, o.cy, o.rx, o.ry, o.tilt, a, b, o.gap || 11.5)
    pts.forEach(([x, y], i) => {
      const u = i / (pts.length - 1), near = Math.sin(u * Math.PI), done = this.progress != null && ((a + (b - a) * u - (this.p0 || 42) + 720) % 360) / 360 <= this.progress
      c.globalAlpha = o.a * (front ? 1 : .85); c.fillStyle = done ? "#ff6b4a" : front ? mix(mix(col, dark, .35), col, near * 1.6) : dark; c.beginPath(); c.arc(x, y, (front ? 1.75 + near * 1.15 : 1.75 - near * .5) * (o.k || 1), 0, TAU); c.fill()
    }); c.globalAlpha = 1
  },
  drawPic(c) {
    const p = this.pic; if (p.a < .01) return
    c.save(); c.globalAlpha = p.a; c.shadowColor = "rgba(2,4,12,.7)"; c.shadowBlur = 70 * this.d; c.shadowOffsetY = 26 * this.d; rr(c, p.x, p.y, p.w, p.h, p.r); c.fillStyle = "#0b0d13"; c.fill(); c.restore()
    c.save(); c.globalAlpha = p.a; rr(c, p.x, p.y, p.w, p.h, p.r); c.clip(); c.imageSmoothingQuality = "high"
    if (this.old) c.drawImage(this.old, p.x, p.y, p.w, p.h)
    if (this.bmp) {
      if (this.wipe < 1) {
        const g = Math.max(11, p.w / 52), at = this.at || [p.x + p.w / 2, p.y + p.h], far = Math.max(...[[p.x, p.y], [p.x + p.w, p.y], [p.x, p.y + p.h], [p.x + p.w, p.y + p.h]].map(([X, Y]) => Math.hypot(X - at[0], Y - at[1])))
        c.save(); c.beginPath(); for (let y = p.y + g / 2; y < p.y + p.h + g; y += g) for (let x = p.x + g / 2; x < p.x + p.w + g; x += g) { const q = clamp(this.wipe * 1.75 - Math.hypot(x - at[0], y - at[1]) / far * .75); if (q > 0) { const r = g * .74 * easeOut(q); c.moveTo(x + r, y); c.arc(x, y, r, 0, TAU) } } c.clip(); c.drawImage(this.bmp, p.x, p.y, p.w, p.h); c.restore()
      } else c.drawImage(this.bmp, p.x, p.y, p.w, p.h)
    }
    c.restore()
    c.globalAlpha = p.a; rr(c, p.x + .5, p.y + .5, p.w - 1, p.h - 1, p.r)
    if (this.unsaved) { c.setLineDash([.1, 9]); c.lineCap = "round"; c.lineWidth = 3.4; c.strokeStyle = "#f4f6fb"; rr(c, p.x - 9, p.y - 9, p.w + 18, p.h + 18, p.r + 9); c.stroke(); c.setLineDash([]) } else { c.strokeStyle = "rgba(200,212,255,.13)"; c.lineWidth = 1; c.stroke() }
    c.globalAlpha = 1
  },
  layers: {},
  layer(key, fn) { this.layers[key] = { a: 0, to: 0, fn } },
  only(key) { for (const k in this.layers) this.layers[k].to = k === key ? 1 : 0; this.dirty = true },
  draw(now) {
    const c = fit(this.cv, this.W, this.H); this.d = Math.min(3, devicePixelRatio || 1); if (!this.pic) return
    this.light(c); for (const k in this.layers) { const l = this.layers[k]; if (l.a > 0) l.fn(c, ease(l.a), now) }
    this.ringHalf(c, 180, 360, false); const o = this.orbit, m = this.moon == null ? null : (this.moon % 360 + 360) % 360
    const moon = () => { const [x, y] = onRing(o.cx, o.cy, o.rx, o.ry, o.tilt, m), dep = .5 + .5 * Math.sin(m * Math.PI / 180); c.globalAlpha = o.a; drawMoon(c, x, y, (o.moonR || 8.5) * (.72 + .28 * dep)); c.globalAlpha = 1 }
    if (m != null && m > 180 && o.a > .01) moon(); this.drawPic(c); this.ringHalf(c, 0, 180, true); if (m != null && m <= 180 && o.a > .01) moon()
    if (this.over && this.pic.a > .5) this.over(c, now)
  },
}
// light colours: the wallpaper's own, lifted so that a black one still gives off a little of the look's accent
function tintOf(L, tiny) { const s = tiny || soft(L.wall)?.tiny; const g = hex(WORLDS[L.world]?.glow || L.ui.accent), out = new Uint8ClampedArray(32 * 18 * 4); if (!s) return out; for (let i = 0; i < out.length; i += 4) { const v = Math.max(s[i], s[i + 1], s[i + 2]) / 255, k = clamp(.75 - v); for (let j = 0; j < 3; j++) out[i + j] = Math.min(255, (s[i + j] * 1.25) * (1 - k) + g[j] * .72 * k + 10) } return out }
