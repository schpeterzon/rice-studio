// Drawing helpers shared by every screen. Everything here is plain 2D drawing (arcs, gradients), so Cairo can do the same.
const TAU = Math.PI * 2
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16))
const mix = (a, b, t) => { const p = hex(a), q = hex(b); t = clamp(t); return "#" + p.map((v, i) => Math.round(v + (q[i] - v) * t).toString(16).padStart(2, "0")).join("") }
const rgba = (h, a) => `rgba(${hex(h).join(",")},${a})`
function fit(cv, w, h) { const d = Math.min(3, window.devicePixelRatio || 1); if (cv.width !== Math.round(w * d) || cv.height !== Math.round(h * d)) { cv.width = Math.round(w * d); cv.height = Math.round(h * d); cv.style.width = w + "px"; cv.style.height = h + "px" } const c = cv.getContext("2d"); c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, w, h); return c }
const lightAt = (x, y, R, L) => { const h = Math.hypot(x, y); return clamp((x / R * L[0] + y / R * L[1] + Math.sqrt(Math.max(0, 1 - (h / R) ** 2)) * L[2]) / Math.hypot(...L)) }
const onRing = (cx, cy, rx, ry, tilt, deg) => { const t = tilt * Math.PI / 180, u = deg * Math.PI / 180, x = rx * Math.cos(u), y = ry * Math.sin(u); return [cx + x * Math.cos(t) - y * Math.sin(t), cy + x * Math.sin(t) + y * Math.cos(t)] }
function ringDots(cx, cy, rx, ry, tilt, a, b, gap) {
  const P = [], len = [0], out = []
  for (let i = 0; i <= 300; i++) { P.push(onRing(cx, cy, rx, ry, tilt, a + (b - a) * i / 300)); if (i) len.push(len[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])) }
  const n = Math.max(2, Math.round(len[300] / gap)); let j = 0
  for (let k = 0; k < n; k++) { const q = len[300] * k / (n - 1); while (j < 300 && len[j] < q) j++; out.push(P[j]) }
  return out
}
// o: {body:[4 colours], lo, hi, ring, L:[x,y,z] light, tilt, moon: degrees | null, back}
function drawPlanet(c, cx, cy, R, o) {
  const s = o.cell || Math.max(2.1, R * .19), L = o.L || [-.6, -.6, .5], tilt = o.tilt ?? 17, rx = R * 1.56, ry = R * .485
  const dot = (x, y, r, col, a = 1) => { c.globalAlpha = a; c.fillStyle = col; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); c.globalAlpha = 1 }
  const gap = Math.max(3.1, s * .98), dr = Math.max(.85, s * .3), back = o.back || mix(o.ring, "#141a30", .5)
  if (o.halo !== 0) { const g = c.createRadialGradient(cx, cy, R * .5, cx, cy, R * 2); g.addColorStop(0, rgba(o.glow || o.body[0], .22 * (o.halo ?? 1))); g.addColorStop(1, rgba(o.glow || o.body[0], 0)); c.fillStyle = g; c.fillRect(cx - R * 2, cy - R * 2, R * 4, R * 4) }
  if (!o.noring) for (const [x, y] of ringDots(cx, cy, rx, ry, tilt, 180, 360, gap)) dot(x, y, dr * .8, back)
  const b = c.createLinearGradient(cx + L[0] * R * 1.1, cy + L[1] * R * 1.1, cx - L[0] * R * 1.1, cy - L[1] * R * 1.1); [0, .3, .62, 1].forEach((p, i) => b.addColorStop(p, o.body[i]))
  c.save(); c.beginPath(); c.arc(cx, cy, R, 0, TAU); c.fillStyle = b; c.fill(); c.clip()
  const n = Math.ceil(R / s)
  for (let j = -n; j <= n; j++) for (let i = -n; i <= n; i++) { const x = i * s, y = j * s, h = Math.hypot(x, y); if (h > R - s * .12) continue; const q = lightAt(x, y, R, L) ** 1.15; dot(cx + x, cy + y, s * (.15 + .39 * q ** .75), mix(o.lo, o.hi, q ** .7 * 1.15), o.dim ?? 1) }
  c.restore()
  if (!o.noring) for (const [x, y] of ringDots(cx, cy, rx, ry, tilt, 0, 180, gap)) dot(x, y, dr, o.ring)
  if (o.moon != null) drawMoon(c, ...onRing(cx, cy, rx, ry, tilt, o.moon), R * .19, o.moonColor || o.ring)
}
function drawMoon(c, x, y, r, col = "#ff6b4a") {
  const g = c.createRadialGradient(x, y, 0, x, y, r * 2.6); g.addColorStop(0, rgba(col, .6)); g.addColorStop(1, rgba(col, 0)); c.fillStyle = g; c.beginPath(); c.arc(x, y, r * 2.6, 0, TAU); c.fill()
  c.fillStyle = col; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill()
}
// Text as a halftone: every dot is as large as the letter covers its cell, lit from the top left like the planet
function dotText(cv, str, { size = 60, cell = 3.4, font = "Geist", weight = 700, color = "#f4f6fb", dark = "#7f8bb0", shade = 1, track = 0, stretch } = {}) {
  const t = document.createElement("canvas"), k = 4, m = t.getContext("2d"); const f = `${stretch ? stretch + " " : ""}${weight} ${size * k}px ${font}`
  m.font = f; m.letterSpacing = track * k + "px"; const w = Math.ceil(m.measureText(str).width / k), h = Math.ceil(size * 1.16)
  t.width = (w + cell * 2) * k; t.height = h * k; const g = t.getContext("2d", { willReadFrequently: true }); g.font = f; g.letterSpacing = track * k + "px"; g.textBaseline = "alphabetic"; g.fillStyle = "#fff"; g.fillText(str, 0, size * .9 * k)
  const d = g.getImageData(0, 0, t.width, t.height).data, c = fit(cv, w + cell, h), nx = Math.ceil((w + cell) / cell), ny = Math.ceil(h / cell)
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    let a = 0, q = 0; const x0 = i * cell * k | 0, y0 = j * cell * k | 0, e = cell * k | 0
    for (let y = y0; y < y0 + e; y += 2) for (let x = x0; x < x0 + e; x += 2) { q++; if (x < t.width && y < t.height) a += d[(y * t.width + x) * 4 + 3] }
    a /= q * 255; if (a < .12) continue
    const lit = clamp(1 - (i / nx * .55 + j / ny * .6) * shade); c.fillStyle = mix(dark, color, lit * 1.25); c.beginPath(); c.arc((i + .5) * cell, (j + .5) * cell, cell * (.18 + .33 * Math.sqrt(a)), 0, TAU); c.fill()
  }
  return [w, h]
}
const WORLDS = {
  orbit:  { body: ["#aab8e6", "#6274b4", "#1d2750", "#0c1124"], lo: "#5468a6", hi: "#ffffff", ring: "#ff6b4a", tilt: 17, glow: "#6f8cff" },
  "b:night": { body: ["#8fa2e8", "#35448f", "#0d1433", "#070a1a"], lo: "#33407e", hi: "#f5ecd6", ring: "#7f9cf5", tilt: -14, L: [-.95, -.28, .12], glow: "#5f78e0" },
  "b:day": { body: ["#f2f8fb", "#bcd6e4", "#7ba3bd", "#466f8c"], lo: "#8fb4c9", hi: "#ffffff", ring: "#f0c987", tilt: 9, L: [-.3, -.4, .9], glow: "#bcd9ea" },
  "b:moss": { body: ["#c4cba6", "#7c8d6c", "#36463a", "#18211b"], lo: "#5d6f56", hi: "#f0e6c8", ring: "#d2b36b", tilt: 24, glow: "#93a681" },
  "b:slate": { body: ["#cdbd97", "#7a7f80", "#3a444e", "#1a2027"], lo: "#626f7b", hi: "#f3e3b9", ring: "#d9796a", tilt: -20, glow: "#9aa4ae" },
}
