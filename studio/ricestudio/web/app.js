const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)]
// el("div.cls", {on…, attributes}, children…)
function el(tag, a, ...kids) { const [t, ...cl] = tag.split("."), n = document.createElement(t || "div"); if (cl.length) n.className = cl.join(" "); if (a && (a.nodeType || typeof a !== "object" || Array.isArray(a))) { kids.unshift(a); a = null } for (const k in a || {}) { const v = a[k]; if (v == null) continue; if (k.startsWith("aria-")) { n.setAttribute(k, String(v)); continue } if (v === false) continue; if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else if (k === "html") n.innerHTML = v; else if (k === "style") n.style.cssText = v; else n.setAttribute(k, v === true ? "" : v) } for (const c of kids.flat()) if (c != null && c !== false) n.append(c); return n }
const ico = (n, s) => { const t = document.createElement("template"); t.innerHTML = icon(n, s); return t.content.firstChild }
const btn = (label, on, { cls = "", ic, title } = {}) => el("button.btn" + (cls ? "." + cls.split(" ").join(".") : ""), { onclick: on, title: title || (!label && ic) || null, "aria-label": title || null }, ic && ico(ic, 18), label || null)
// what the page knows: the open view, the selected and the used look, and what Rice Studio said about the desktop
const S = { view: "looks", sel: null, used: null, size: "wide", parts: {}, busy: null, since: "", outside: null, update: null, osIcon: "\uf31a" }
let order = [], app, views = {}
const STAGE = {}, ENTER = {}, LEAVE = {}, VIEW = {}, RESIZE = {}
const boxOf = n => n.getBoundingClientRect()
// a planet as an element; the moon shows which one is in use
function planet(world, R, { moon = null, noring, pad = 1.75 } = {}) { const s = Math.round(R * pad * 2), cv = el("canvas"), c = fit(cv, s, s); drawPlanet(c, s / 2, s / 2, R, { ...WORLDS[world], halo: 0, moon, moonColor: "#ff6b4a", noring, cell: R < 14 ? R * .27 : undefined }); return cv }
function paletteDots(L) { const t = TERM[L.term], cv = el("canvas.dots"), cols = [t.accent, ...t.c.slice(1, 7), t.fg], c = fit(cv, 200, 18); let x = 9; cols.forEach((k, i) => { const r = 9 - i * .72; c.fillStyle = k; c.beginPath(); c.arc(x, 9, r, 0, TAU); c.fill(); x += r + (9 - (i + 1) * .72) + 6 }); return cv }
// the look's name in dots: as big as the column allows, on two lines if needed
function nameCanvas(str, max = 360, big = 112) {
  if (S.size === "small") { max = Math.min(max, app.clientWidth - 40); big = Math.min(big, 64) }
  const cv = el("canvas.name", { role: "img", "aria-label": str }), words = str.split(" "), m = canvas(1, 1).getContext("2d"), wide = (s, px) => { m.font = `700 ${px}px ${NAMEFONT}`; m.letterSpacing = -px * .02 + "px"; return m.measureText(s).width }
  let px = big, lines = [str]; const fits = () => lines.every(l => wide(l, px) <= max)
  while (!fits() && px > 72) px -= 4; if (!fits() && words.length > 1) { px = Math.min(big, 88); const half = Math.ceil(words.length / 2); lines = [words.slice(0, half).join(" "), words.slice(half).join(" ")] } while (!fits() && px > 30) px -= 2
  dotLines(cv, lines, px); return cv
}
const NAMEFONT = "Geist"
function dotLines(cv, lines, px, { cell = Math.max(2.6, px / 21), color = "#ffffff", dark = "#6b78a8", lh = .98 } = {}) {
  const k = 4, t = canvas(1, 1), g = t.getContext("2d", { willReadFrequently: true }), f = `700 ${px * k}px ${NAMEFONT}`, sp = -px * .02 * k + "px"; g.font = f; g.letterSpacing = sp
  const w = Math.ceil(Math.max(...lines.map(l => g.measureText(l).width)) / k + cell), H = Math.ceil(px * (.78 + .22 + (lines.length - 1) * lh)); t.width = (w + cell * 2) * k; t.height = (H + cell) * k; g.font = f; g.letterSpacing = sp; g.fillStyle = "#fff"; lines.forEach((l, i) => g.fillText(l, 0, (px * (.76 + i * lh)) * k))
  const d = g.getImageData(0, 0, t.width, t.height).data, c = fit(cv, w, H), nx = Math.ceil(w / cell), ny = Math.ceil(H / cell)
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { let a = 0, q = 0; const e = cell * k; for (let y = j * e | 0; y < (j + 1) * e; y += 2) for (let x = i * e | 0; x < (i + 1) * e; x += 2) { q++; if (x < t.width && y < t.height) a += d[(y * t.width + x) * 4 + 3] } a /= q * 255; if (a < .14) continue; const lit = clamp(1.18 - i / nx * .55 - j / ny * .42); c.fillStyle = mix(dark, color, lit); c.beginPath(); c.arc((i + .5) * cell, (j + .5) * cell, cell * (.17 + .335 * Math.sqrt(a)), 0, TAU); c.fill() }
}
// ---------------------------------------------------------------- shell
const NAV = [["looks", "Looks"], ["live", "Live wallpaper"], ["fetch", "Fetch"], ["schedule", "Schedule"], ["restore", "Restore points"]]
function build(root) {
  app = root; app.classList.add("app"); app.append(el("canvas", { id: "stage" }))
  const rail = el("aside.rail"), main = el("main.main"); app.append(el("div.frame", {}, rail, main))
  const max = el("button.rb", { title: "Maximise", onclick: () => rice.call("win", "max") }, ico("max", 18))
  rice.on("maximized", on => max.title = on ? "Restore size" : "Maximise")
  app.append(el("div.bar", {}, el("button.rb", { title: "Menu", onclick: e => openMenu(e.currentTarget) }, ico("menu", 18)),
    el("button.rb", { title: "Minimise", onclick: () => rice.call("win", "min") }, ico("min", 18)), max,
    el("button.rb", { title: "Close", onclick: () => rice.call("win", "close") }, ico("close", 18))))
  Stage.init($("#stage")); drawRail()
  for (const k of [...NAV.map(n => n[0]), "edit"]) if (VIEW[k]) { const v = el("section.view.v-" + k); views[k] = v; main.append(v); VIEW[k](v) }
  shelfControls(root); new ResizeObserver(() => relayout(true)).observe(app); relayout(true); go(S.view, true)
  // words or a list that grow or shrink leave the picture more or less room
  const room = new ResizeObserver(es => { const v = views[S.view], p = aim.at; if (!v || !es.some(e => v.contains(e.target))) return; const o = boxOf(app), b = boxOf($("[data-pic]", v)); if (!p || [b.width - p.w, b.height - p.h, b.left - o.left - p.x, b.top - o.top - p.y].some(d => Math.abs(d) > 1)) aim() })
  for (const b of $$("[data-pic]", root)) { room.observe(b); room.observe(b.parentNode) }   // the room can shrink while the picture in it only moves
  // the empty space at the top moves the window, a double click there maximises it
  const empty = e => e.button === 0 && e.clientY < 56 && !popped && !dialog.shut && !e.target.closest("button,input,a,.pop,.dlg,.card,.rail nav")
  app.addEventListener("mousedown", e => { if (empty(e) && e.detail === 1) rice.call("win", "move") })
  app.addEventListener("dblclick", e => { if (empty(e)) rice.call("win", "max") })
}
function drawRail() {
  if (S.view === "edit") return drawEditRail()
  const r = $(".rail"), out = S.outside && !S.outside.seen && !S.later
  r.replaceChildren(el("div.brand", { html: BRANDSVG + "<span>Rice Studio</span>" }),
    el("nav.nav", {}, ...NAV.filter(([k]) => VIEW[k]).map(([k, n]) => el("button", { "aria-current": S.view === k, onclick: () => go(k), "data-k": k, title: n }, ico(k), el("span", n))), el("i")),
    el("div.railend", {}, S.update && note("An update is ready", "Install it", () => updateDialog()), out && S.view !== "looks" && note("Your desktop changed", "Have a look", () => { go("looks"); pick(OUT) }), inUse()))
  moonNav()
}
function moonNav() { const n = $(".nav"), i = n && $("i", n), b = n && $("[aria-current=true]", n); if (i && b) i.style.transform = `translateY(${b.offsetTop + b.offsetHeight / 2 - 3.5}px)` }
const note = (t, a, on) => el("div.note", {}, el("b", t), el("button", { onclick: on }, a))
function inUse() {
  const k = S.used, L = LOOKS[k], out = k === OUT, show = () => { if (L) pick(k); go("looks") }
  return el("button.inuse", { onclick: () => S.view === "edit" ? leaveEdit(show) : show() }, planet(L ? L.world : "orbit", 13, { moon: 42 }),
    el("span", {}, el("small", out || !L ? "Not saved yet" : "In use"), el("b", out || !L ? "Your desktop" : L.name)))
}
function relayout(instant) { const w = app.clientWidth, h = app.clientHeight; if (!w) return; const os = S.size; S.size = w >= 1100 ? "wide" : w >= 620 ? "mid" : "small"; app.dataset.size = S.size; Stage.W = w; Stage.H = h; if (os !== S.size) for (const k in RESIZE) RESIZE[k](); aim(instant); moonNav(); if (S.view === "restore") { layPoints(); centerPoint() } else $(".row [aria-selected=true]", views[S.view])?.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" }) }
// the stage follows the empty box each view reserves for it
function aim(instant) {
  const v = views[S.view], b = v && $("[data-pic]", v); if (!b) return; const a = boxOf(app), r = boxOf(b), P = { x: r.left - a.left, y: r.top - a.top, w: r.width, h: r.height, r: 14, a: 1 }; aim.at = P
  const O = (STAGE[S.view] || stdOrbit)(P); const old = Stage.to || Stage.pic; Stage.place(O.pic || P, O.orbit, instant); if (!old || Math.abs(old.w - P.w) > 1 || Math.abs(old.h - P.h) > 1) Stage.render()
}
const stdOrbit = P => ({ orbit: { cx: P.x + P.w / 2, cy: P.y + P.h * .55, rx: P.w * .5 + Math.min(58, P.w * .08), ry: P.h * .45, tilt: 9, a: 1 } })
function go(k, instant) { if (S.view === k && !instant) return; const was = S.view; if (!instant) LEAVE[was]?.(); S.view = k; Stage.only(null); Stage.unsaved = false; for (const n in views) { views[n].classList.toggle("on", n === k); views[n].inert = n !== k } $$(".nav button").forEach(b => b.setAttribute("aria-current", b.dataset.k === (k === "edit" ? ED.sec : k))); moonNav(); if (k === "looks") fillInfo(); drawRail(); ENTER[k]?.(instant); aim(instant) }
// the row of cards: arrow buttons, and arrow keys that move the selection
function shelfControls(root) {
  for (const shelf of $$(".shelf", root)) {
    const row = $(".row", shelf), head = $(".shead", shelf), pair = el("div.paging")
    for (const [dir, label] of [[-1, "Previous"], [1, "Next"]]) pair.append(btn("", () => row.scrollBy({ left: dir * (row.clientWidth - 68), behavior: REDUCED ? "instant" : "smooth" }), { ic: "back", cls: "s round plain", title: label }))
    head.append(pair)
    const update = () => { const end = row.scrollWidth - row.clientWidth; pair.hidden = end <= 1; pair.firstChild.disabled = row.scrollLeft < 1; pair.lastChild.disabled = row.scrollLeft >= end - 1 }
    row.addEventListener("scroll", update); new ResizeObserver(update).observe(row); new MutationObserver(update).observe(row, { childList: true })
    row.addEventListener("wheel", e => { if (!e.deltaX && row.scrollWidth > row.clientWidth) { e.preventDefault(); row.scrollLeft += e.deltaY } }, { passive: false })
    row.addEventListener("keydown", e => {
      const next = { ArrowLeft: e.target.previousElementSibling, ArrowRight: e.target.nextElementSibling }[e.key]; if (!next) return
      e.preventDefault(); next.focus({ preventScroll: true }); next.scrollIntoView({ block: "nearest", inline: "nearest" }); if (!next.classList.contains("add")) next.click()
    })
  }
}
