// The desktop painter: wallpaper, panels, a file manager and a terminal, in logical pixels of a 720 high screen (1280 wide at 16:9).
const SOFT = {}
const UIF = "Instrument", MONOS = "JBMono, Nerd, \"Symbols Nerd Font Mono\", monospace", MONO = MONOS
const canvas = (w, h) => Object.assign(document.createElement("canvas"), { width: Math.max(1, Math.round(w)), height: Math.max(1, Math.round(h)) })
const rr = (c, x, y, w, h, r) => { c.beginPath(); c.roundRect(x, y, w, h, r) }
function cover(c, im, x, y, w, h) { const s = Math.max(w / im.width, h / im.height), sw = w / s, sh = h / s; c.drawImage(im, (im.width - sw) / 2, (im.height - sh) / 2, sw, sh, x, y, w, h) }
// a very soft copy of a wallpaper: behind see-through windows, and as the light around the stage
function soft(name) {
  if (!name) return null
  if (SOFT[name]) return SOFT[name]
  const im = wallPic(name); if (!im) return null
  // WebKit has no canvas filter: shrinking and enlarging in steps blurs just as well
  const steps = [[160, 90], [48, 27], [24, 14], [48, 27], [160, 90], [320, 180]]
  let from = im
  for (const [w, h] of steps) { const t = canvas(w, h), g = t.getContext("2d"); g.imageSmoothingQuality = "high"; from === im ? cover(g, im, 0, 0, w, h) : g.drawImage(from, 0, 0, w, h); from = t }
  const t = canvas(32, 18), g = t.getContext("2d", { willReadFrequently: true }); g.drawImage(from, 0, 0, 32, 18)
  from.tiny = g.getImageData(0, 0, 32, 18).data
  return SOFT[name] = from
}
function label(c, s, x, y, px, col, { w = 400, f = UIF, al = "left", max } = {}) {
  c.font = `${w} ${px}px ${f}`; c.fillStyle = col; c.textAlign = al; c.textBaseline = "alphabetic"
  if (max && c.measureText(s).width > max) { while (s.length > 1 && c.measureText(s + "…").width > max) s = s.slice(0, -1); s += "…" }
  c.fillText(s, x, y); c.textAlign = "left"
}
// ---- the fetch: a logo made of pixels ({w,h,px}, two per line of text) or of letters ({w,h,text}), and the info lines, both as they come from webdata.fetch_data
const NOLOGO = { w: 0, h: 0, px: [] }
const logoPixels = F => F?.logo || NOLOGO
const fetchLines = (L, F = L.fetch) => F?.info || []
const lineWidth = l => l.reduce((n, s) => n + [...s[0]].length, 0)
function promptLines(L, name = S.user || "you") {
  const t = TERM[L.term], a = t.accent, s = L.prompt === "raw" ? "informative" : L.prompt, long = s === "informative" || s === "two-line", head = []
  if (s === "two-line") head.push(["╭─ ", t.c[8]])
  if (s !== "minimal" && L.osIcon) head.push([S.osIcon + " ", a])
  if (long && L.showUser) head.push([name + " ", t.c[8]])
  head.push(["\uf07b ~/dotfiles ", t.c[12], 1], ["\ue0a0 main ", t.c[2]])
  if (long) head.push(["\ue73c 3.14 ", t.c[3]])
  const mark = { minimal: "› ", lean: "❯ ", informative: "❯ ", "two-line": "╰─❯ " }[s] || "❯ "
  return long ? [head, [[mark, a, 1]]] : [[...head, [mark, a, 1]]]
}
// ---- one line of terminal text on a fixed grid
function cells(c, segs, x, y, cw, fs, font) { const MONO = (font ? `"${font}", ` : "") + MONOS; for (const [s, col, b] of segs) { c.font = `${b ? 700 : 400} ${fs}px ${MONO}`; c.fillStyle = col; for (const ch of s) { if (ch !== " ") { if (ch === "●") { c.beginPath(); c.arc(x + cw * .5, y - fs * .32, fs * .36, 0, TAU); c.fill() } else c.fillText(ch, x, y) } x += cw } } return x }
// letters of a braille or ASCII logo; reveal: how much of the effect has played
function letters(c, P, x, y, cw, ch, fs, reveal, font) {
  P.text.forEach((row, j) => {
    if (reveal >= 1) return cells(c, row, x, y + j * ch + fs * .95, cw, fs, font)
    let i = 0
    cells(c, row.map(([s, col, b]) => [[...s].map(k => ((i++ * 73856093 ^ j * 19349663) >>> 0) % 1000 / 1000 < reveal * 1.15 ? k : " ").join(""), col, b]), x, y + j * ch + fs * .95, cw, fs, font)
  })
}
function pixels(c, P, x, y, s, reveal = 1, seed = 0, fx = "decode") {
  if (!P.w) return
  if (reveal >= 1) { if (!P.cv) P.cv = pixelBitmap(P); c.drawImage(P.cv, x, y, P.w * s, P.h * s); return }
  const cols = P.cols || (P.cols = [...new Set(P.px.filter(Boolean))].slice(0, 40)), tick = reveal * 26 | 0
  for (let j = 0; j < P.h; j++) for (let i = 0; i < P.w; i++) {
    let p = P.px[j * P.w + i], X = i; const h = ((i * 73856093 ^ j * 19349663 ^ seed) >>> 0) % 1000 / 1000
    if (fx === "typewriter") { if (j * P.w + i > reveal * P.w * P.h * 1.02) return }
    else if (fx === "glitch") { const q = ((j * 2654435761 ^ tick * 40503) >>> 0) % 1000 / 1000; X += q < .5 * (1 - reveal) ? Math.round((q * 40 - 8) * (1 - reveal)) : 0; if (h > reveal * 1.6) continue }
    else { const at = .15 + h * .75; if (reveal < at - .3) continue; if (reveal < at) { const r = ((i * 83492791 ^ j * 19349663 ^ tick * 7919) >>> 0) % 1000 / 1000; if (r > (p ? .55 : .06)) continue; p = cols[(r * 9973 | 0) % cols.length]; c.globalAlpha = .6 } }
    if (p) { c.fillStyle = p; c.fillRect(x + X * s, y + j * s, s + .35, s + .35) } c.globalAlpha = 1
  }
}
function pixelBitmap(P) { const q = 12, a = canvas(P.w * q, P.h * q), g = a.getContext("2d"); for (let j = 0; j < P.h; j++) for (let i = 0; i < P.w; i++) { const p = P.px[j * P.w + i]; if (p) { g.fillStyle = p; g.fillRect(i * q, j * q, q, q) } } return a }
function paintTerminal(c, x, y, w, h, L, o = {}) {
  const t = TERM[L.term], F = "fetch" in o ? o.fetch : L.fetch, P = logoPixels(F), lines = fetchLines(L, F), pr = promptLines(L), rev = o.reveal ?? 1, pad = L.pad, r = L.radius
  // a fetch that is wider or taller than this window is drawn a little smaller, never cut off
  const cols = (P.w ? P.w + 4 : 1) + Math.max(0, ...lines.map(lineWidth)), rows = 4.5 + pr.length + Math.max(P.text ? P.h : P.h * .45, lines.length)
  const extra = (L.titlebar ? 30 : 0) + (L.tabs && L.tabs !== "hidden" ? 28 : 0)
  const fs = Math.min((o.fs || 13.2) * (o.fs ? 1 : L.size / 12), (w - pad * 2) / cols / .6, (h - pad * 2 - extra) / rows / 1.36), cw = fs * .6, ch = fs * 1.36
  c.save(); c.shadowColor = "rgba(0,0,0,.5)"; c.shadowBlur = 40 * (o.k || 1); c.shadowOffsetY = 14 * (o.k || 1); rr(c, x, y, w, h, r); c.fillStyle = L.opacity >= .99 ? t.bg : "rgba(0,0,0,.35)"; c.fill(); c.restore()
  c.save(); rr(c, x, y, w, h, r); c.clip(); const back = L.blur === 0 ? wallPic(L.wall) : soft(L.wall); if (back && L.opacity < .99) cover(c, back, 0, 0, o.dw || 1280, 720); c.fillStyle = rgba(t.bg, L.opacity); c.fillRect(x, y, w, h); c.restore()
  rr(c, x + .5, y + .5, w - 1, h - 1, r); c.strokeStyle = L.border ? L.borderColor || t.accent : rgba(L.ui.dark ? "#ffffff" : "#1a2a38", L.ui.dark ? .1 : .14); c.lineWidth = L.border || 1; c.stroke()
  let top = y + pad
  if (L.titlebar) { c.save(); rr(c, x, y, w, h, r); c.clip(); c.fillStyle = L.ui.win; c.fillRect(x, y, w, 30); c.restore(); label(c, "kitty", x + w / 2, y + 20, 12.5, L.ui.text, { w: 500, al: "center" }); wbtns(c, x + w - 16, y + 15, L.ui.text); top += 30 }
  if (L.tabs && L.tabs !== "hidden") top += tabbar(c, x, top - pad + 4, w, L, fs)
  let ty = top + fs; const X = x + pad
  c.save(); rr(c, x, y, w, h, r); c.clip()
  cells(c, [...pr.at(-1).slice(-1), [F ? "fetch" : "ls", t.fg]], X, ty, cw, fs, L.font); ty += ch * 1.55
  const ly = ty - fs * .8, logoH = P.text ? P.h * ch : P.h * cw, infoH = lines.length * ch, both = F ? Math.max(logoH, infoH) : ch
  if (F) {
    if (P.text) letters(c, P, X + cw, ly + (both - logoH) / 2, cw, ch, fs, rev, L.font); else pixels(c, P, X + cw, ly + (both - logoH) / 2, cw, rev, 7, F.effect)
    const ix = X + cw + (P.w ? P.w * cw + cw * 3 : 0); lines.forEach((l, i) => { if (rev >= 1 || i / lines.length < (rev - .25) * 1.5) cells(c, l, ix, ly + (both - infoH) / 2 + i * ch + fs * .95, cw, fs, L.font) })
  } else cells(c, [["Desktop  Documents  Music  Pictures", t.c[4], 1]], X, ly + fs * .95, cw, fs, L.font)
  ty = ly + both + ch * 1.25
  if (rev >= 1) pr.forEach((l, i) => { const ex = cells(c, l, X, ty + i * ch * 1.08, cw, fs, L.font); if (i === pr.length - 1) { c.fillStyle = t.cursor; c.fillRect(ex, ty + i * ch * 1.08 - fs * .92, cw, fs * 1.18) } })
  c.restore()
  return { prompt: [X, ty - fs, w - pad * 2, pr.length * ch * 1.1], fetch: [X, ly, w - pad * 2, both] }
}
function tabbar(c, x, y, w, L, fs) {
  const t = TERM[L.term], th = fs * 1.55; let tx = x + L.pad * .6; ["zsh", "btop", "nvim"].forEach((s, i) => {
    const tw = s.length * fs * .6 + fs * 2, on = !i, bg = on ? t.accent : t.c[0]; c.fillStyle = bg
    if (L.tabs === "powerline") { rr(c, tx, y, tw, th, th / 2); c.fill() } else if (L.tabs === "slant") { const k = th * .45; c.beginPath(); c.moveTo(tx + k, y); c.lineTo(tx + tw + k, y); c.lineTo(tx + tw, y + th); c.lineTo(tx, y + th); c.fill() }
    else if (L.tabs === "fade") { const g = c.createLinearGradient(tx, 0, tx + tw, 0);[[0, 0], [.2, 1], [.8, 1], [1, 0]].forEach(([p, a]) => g.addColorStop(p, rgba(bg, a))); c.fillStyle = g; c.fillRect(tx, y, tw, th) } else { if (on) c.fillRect(tx, y, tw, th) }
    label(c, s, tx + tw / 2 + (L.tabs === "slant" ? th * .22 : 0), y + th * .7, fs * .88, on ? t.bg : t.fg, { f: MONO, w: on ? 700 : 400, al: "center" }); tx += tw + fs * .35
  }); return th + 8
}
const wbtns = (c, x, y, col) => { c.strokeStyle = col; c.globalAlpha = .7; c.lineWidth = 1.3; c.lineCap = "round"; c.beginPath(); c.moveTo(x - 4, y - 4); c.lineTo(x + 4, y + 4); c.moveTo(x + 4, y - 4); c.lineTo(x - 4, y + 4); c.moveTo(x - 26, y + 2); c.lineTo(x - 22, y - 2); c.lineTo(x - 18, y + 2); c.moveTo(x - 48, y - 2); c.lineTo(x - 44, y + 2); c.lineTo(x - 40, y - 2); c.stroke(); c.globalAlpha = 1 }
function folder(c, x, y, s, col, dark) { const g = c.createLinearGradient(0, y, 0, y + s * .78); g.addColorStop(0, mix(col, "#ffffff", dark ? .22 : .3)); g.addColorStop(1, mix(col, "#000000", .1)); c.fillStyle = mix(col, "#000000", .22); rr(c, x, y + s * .06, s * .5, s * .3, s * .08); c.fill(); rr(c, x, y + s * .14, s, s * .62, s * .1); c.fillStyle = g; c.fill() }
function paintFiles(c, x, y, w, h, L) {
  const u = L.ui, r = Math.max(6, Math.min(12, L.radius)), sw = w * .27
  c.save(); c.shadowColor = "rgba(0,0,0,.45)"; c.shadowBlur = 40; c.shadowOffsetY = 14; rr(c, x, y, w, h, r); c.fillStyle = u.win; c.fill(); c.restore()
  c.save(); rr(c, x, y, w, h, r); c.clip(); c.fillStyle = u.side; c.fillRect(x, y, sw, h); c.fillStyle = rgba(u.text, .07); c.fillRect(x + sw, y, 1, h); c.fillRect(x, y + 38, w, 1)
  label(c, "Home", x + sw + 20, y + 24, 13, u.text, { w: 600 }); label(c, "/  Pictures", x + sw + 62, y + 24, 13, u.dim); wbtns(c, x + w - 20, y + 19, u.text)
  ;["Home", "Desktop", "Documents", "Downloads", "Music", "Pictures"].forEach((s, i) => { const yy = y + 62 + i * 27, on = i === 5; if (on) { rr(c, x + 8, yy - 13, sw - 16, 24, 6); c.fillStyle = rgba(u.accent, .22); c.fill() } c.beginPath(); c.arc(x + 23, yy - 1, 4.2, 0, TAU); c.fillStyle = on ? u.accent : rgba(u.dim, .8); c.fill(); label(c, s, x + 36, yy + 3.5, 12, on ? u.text : u.dim, { w: on ? 600 : 450, max: sw - 46 }) })
  const cols = Math.max(2, Math.floor((w - sw - 20) / 92)), cx = (w - sw - 20) / cols
  ;["Wallpapers", "Screens", "Camera", "Icons", "Sketches", "Posters", "Shared", "Archive"].slice(0, cols * 2).forEach((s, i) => { const fx = x + sw + 10 + (i % cols) * cx + cx / 2, fy = y + 60 + ((i / cols) | 0) * 98; folder(c, fx - 27, fy, 54, u.accent, u.dark); label(c, s, fx, fy + 62, 11.5, u.text, { al: "center", max: cx - 6 }) })
  c.restore(); rr(c, x + .5, y + .5, w - 1, h - 1, r); c.strokeStyle = rgba(u.dark ? "#ffffff" : "#1a2a38", .1); c.lineWidth = 1; c.stroke()
}
const APPS = [["#5fa8ff", "#2f6fe0"], ["#ffc46b", "#ee8f2f"], ["#3b4256", "#1d2231"], ["#7be0b0", "#2fa57a"], ["#c9a4ff", "#7f5fe0"]]
function paintPanels(c, L, dw) {
  const u = L.ui, S = soft(L.wall), glass = (x, y, w, h, r) => { c.save(); c.shadowColor = "rgba(0,0,0,.35)"; c.shadowBlur = 22; c.shadowOffsetY = 6; rr(c, x, y, w, h, r); c.fillStyle = "rgba(0,0,0,.2)"; c.fill(); c.restore(); c.save(); rr(c, x, y, w, h, r); c.clip(); if (S) cover(c, S, 0, 0, dw, 720); c.fillStyle = rgba(u.panel, u.dark ? .78 : .82); c.fillRect(x, y, w, h); c.restore(); if (r) { rr(c, x + .5, y + .5, w - 1, h - 1, r); c.strokeStyle = rgba(u.dark ? "#ffffff" : "#1a2a38", .08); c.lineWidth = 1; c.stroke() } }
  const u_ = u, dots = (x, y) => { c.fillStyle = rgba(u.panelText, .75); for (let i = 0; i < 3; i++) { c.beginPath(); c.arc(x, y + 5 + i * 12, 2.4, 0, TAU); c.fill() } }
  const start = (x, y, s) => { c.save(); c.beginPath(); c.arc(x + s / 2, y + s / 2, s * .3, 0, TAU); c.fillStyle = u.accent; c.fill(); c.strokeStyle = u.panelText; c.lineWidth = s * .065; c.beginPath(); c.ellipse(x + s / 2, y + s / 2, s * .5, s * .17, -.3, 0, TAU); c.stroke(); c.restore() }
  const app = (i, x, y, s, on) => { const g = c.createLinearGradient(0, y, 0, y + s); g.addColorStop(0, APPS[i][0]); g.addColorStop(1, APPS[i][1]); c.fillStyle = g; rr(c, x, y, s, s, s * .27); c.fill(); c.fillStyle = "rgba(255,255,255,.92)"; c.strokeStyle = "rgba(255,255,255,.92)"; c.lineWidth = s * .08; c.lineCap = "round"; const X = x + s / 2, Y = y + s / 2
    if (i === 0) { c.beginPath(); c.arc(X, Y, s * .24, 0, TAU); c.stroke(); c.beginPath(); c.arc(X, Y, s * .09, 0, TAU); c.fill() } if (i === 1) { rr(c, X - s * .24, Y - s * .16, s * .48, s * .34, s * .06); c.fill() } if (i === 2) { c.beginPath(); c.moveTo(X - s * .2, Y - s * .14); c.lineTo(X - s * .05, Y); c.lineTo(X - s * .2, Y + s * .14); c.moveTo(X + s * .04, Y + s * .15); c.lineTo(X + s * .22, Y + s * .15); c.stroke() } if (i === 3) { c.beginPath(); c.arc(X - s * .1, Y + s * .14, s * .1, 0, TAU); c.fill(); c.beginPath(); c.moveTo(X, Y + s * .14); c.lineTo(X, Y - s * .22); c.lineTo(X + s * .18, Y - s * .16); c.stroke() } if (i === 4) { rr(c, X - s * .22, Y - s * .17, s * .44, s * .32, s * .08); c.stroke(); c.beginPath(); c.arc(X, Y, s * .05, 0, TAU); c.fill() }
    if (on) { c.fillStyle = u.accent; c.beginPath(); c.arc(X, y + s + 5, 1.9, 0, TAU); c.fill() } }
  const tray = (x, y) => { c.fillStyle = c.strokeStyle = u.panelText; c.globalAlpha = .8; c.lineWidth = 1.5; for (let i = 0; i < 3; i++) { c.beginPath(); c.arc(x - i * 20, y + 4, 2 + 0, 0, TAU); if (i === 0) { c.beginPath(); c.moveTo(x - 5, y + 2); c.arc(x, y + 5, 6, Math.PI * 1.2, Math.PI * 1.8); c.stroke(); c.beginPath(); c.arc(x, y + 4, 1.7, 0, TAU); c.fill() } if (i === 1) { c.beginPath(); c.moveTo(x - 25, y - 2); c.lineTo(x - 22, y - 2); c.lineTo(x - 18, y - 5); c.lineTo(x - 18, y + 5); c.lineTo(x - 22, y + 2); c.lineTo(x - 25, y + 2); c.closePath(); c.fill() } if (i === 2) { rr(c, x - 47, y - 4, 13, 8, 2); c.stroke(); c.fillRect(x - 45.5, y - 2.5, 7, 5) } } c.globalAlpha = 1 }
  for (const p of bars(L)) {
    const t = thick(p), side = p.at === "left" || p.at === "right", m = p.floating ? 8 : 0, u = t * .62, gap = t * .24
    // every widget: how long it is along the panel, and how it is drawn there
    const parts = p.widgets.flatMap(n => widget(n, side, u, gap)), fixed = parts.reduce((a, w) => a + w[0], 0) + gap * (parts.length + 1)
    const full = (side ? 720 : dw) - m * 2, len = p.fit ? Math.min(full, fixed) : full, free = Math.max(0, len - fixed), from = m + (full - len) / 2
    let flex = parts.filter(w => w[1] === "space").length, at = from + gap
    const across = p.at === "bottom" ? 720 - t - m : p.at === "right" ? dw - t - m : m
    side ? glass(across, from, t, len, m ? 12 : 0) : glass(from, across, len, t, m ? 12 : 0)
    let opened = false
    for (const [w, kind, i] of parts) {
      if (!flex && !p.fit && !opened && /^(tray|clock|show)$/.test(kind)) { at += free; opened = true }
      const x = side ? across + (t - u) / 2 : at, y = side ? at : across + (t - u) / 2, mid = across + t / 2
      if (kind === "space") at += free / flex
      else if (kind === "menu") start(x, y, u)
      else if (kind === "app") app(i, x, y, u, !side && t > 34 && (i === 1 || i === 2))
      else if (kind === "words") label(c, "File   Edit   View   Go", x, mid + 4.4, 12.5, rgba(u_.panelText, .75))
      else if (kind === "tray") side ? dots(mid, at) : tray(at + w - 8, mid - 4)
      else if (kind === "clock") side ? (label(c, "21", mid, at + 13, 13.5, u_.panelText, { w: 700, al: "center" }), label(c, "47", mid, at + 29, 13.5, u_.panelText, { w: 500, al: "center" })) : label(c, "21:47", at, mid + 4.8, 13.5, u_.panelText, { w: 600 })
      else { rr(c, side ? mid - u * .32 : at, side ? at : mid - u * .32, u * .64, u * .64, u * .18); c.fillStyle = rgba(u_.panelText, .38); c.fill() }
      at += w + gap
    }
  }
}
// the bars to draw: a look that leaves the panels alone is shown with an ordinary one
const PLAIN = [{ at: "bottom", size: 44, floating: true, fit: false, widgets: ["App menu", "Taskbar", "System tray", "Clock"] }]
const bars = L => L.panels || PLAIN
const thick = p => clamp(p.size * .8, 26, 54)
function widget(name, side, u, gap) {
  if (name === "App menu" || name === "App dashboard") return [[u, "menu"]]
  if (name.startsWith("Taskbar")) return APPS.map((_, i) => [u, "app", i])
  if (name === "Spacer") return [[0, "space"]]
  if (name === "Global menu") return side ? [] : [[142, "words"]]
  if (name === "System tray") return [[side ? 34 : 58, "tray"]]
  if (name === "Clock") return [[side ? 34 : 36, "clock"]]
  if (name === "Show desktop") return [[u * .5, "show"]]
  return [[u * .64, "other"]]
}
// where the two windows go: inside the space that the panels leave free
function places(L, dw) {
  const room = { left: 0, right: 0, top: 0, bottom: 0 }
  for (const p of bars(L)) room[p.at] = Math.max(room[p.at], thick(p) + (p.floating ? 8 : 0))
  const x0 = room.left, x1 = dw - room.right, y0 = room.top, y1 = 720 - room.bottom, w = x1 - x0, h = y1 - y0
  const tw = Math.min(660, w * .56), th = Math.min(392, h * .62), fw = Math.min(580, w * .47), fh = Math.min(336, h * .52)
  if (w < 900) { const q = Math.min(660, w * .86); return { term: [x0 + (w - q) / 2, y0 + h * .14, q, Math.min(420, h * .6)] } }
  const inset = Math.max(40, (w - tw - fw + 44) / 2)
  return { term: [x0 + inset, y0 + h * .075, tw, th], files: [x1 - inset - fw, y1 - h * .07 - fh, fw, fh] }
}
function paintDesktop(c, W, H, L, o = {}) {
  const dw = 720 * W / H, cam = o.cam || { x: dw / 2, y: 360, z: 1 }, k = H / 720 * cam.z
  c.save(); c.translate(W / 2 - cam.x * k, H / 2 - cam.y * k); c.scale(k, k); c.imageSmoothingQuality = "high"
  if (o.scene) c.drawImage(o.scene, 0, 0, dw, 720); else paintWall(c, L, dw)
  let hit = {}
  if (!o.noWindows) {
    const at = places(L, dw)
    if (!o.noFiles && at.files) paintFiles(c, ...at.files, L)
    hit = paintTerminal(c, ...at.term, L, { dw, reveal: o.reveal, k: 1, ...("fetch" in o ? { fetch: o.fetch } : {}) }); hit.term = at.term
  }
  if (!o.noPanel) paintPanels(c, L, dw)
  c.restore(); return hit
}
function paintWall(c, L, dw) {
  const im = wallPic(L.wall)
  if (im) return cover(c, im, 0, 0, dw, 720)
  const g = c.createLinearGradient(0, 0, dw, 720); g.addColorStop(0, mix(L.ui.win, L.ui.accent, .22)); g.addColorStop(1, L.ui.win); c.fillStyle = g; c.fillRect(0, 0, dw, 720)
}
// the Fetch screen: one large terminal in the middle of the wallpaper
function paintFetch(c, W, H, L, F, reveal = 1) {
  const k = H / 720, dw = W / k; c.save(); c.scale(k, k); paintWall(c, L, dw)
  const P = logoPixels(F), lines = fetchLines(L, F), cols = 6 + P.w + Math.max(8, ...lines.map(lineWidth)), rows = 5 + Math.max(P.text ? P.h : P.h / 2, lines.length)
  const fs = Math.min((dw - 190) / cols / .6, 500 / rows / 1.36, 21), w = cols * fs * .6 + L.pad * 2, h = (rows + (promptLines(L).length - 1)) * fs * 1.36 + L.pad * 2 + (L.titlebar ? 30 : 0)
  const hit = paintTerminal(c, (dw - w) / 2, (720 - h) / 2, w, h, { ...L, size: 12, tabs: null }, { dw, fetch: F, reveal, fs }); c.restore(); return hit
}
