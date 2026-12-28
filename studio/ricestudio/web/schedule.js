// ---------------------------------------------------------------- schedule: the icon as a clock. The moon is now, the ring is the day
const SC = { on: false, at: null, slots: [], ready: false }
const nowH = () => { const d = new Date(); return d.getHours() + d.getMinutes() / 60 }
const hm = h => { const m = Math.round(((h % 24) + 24) % 24 * 60) % 1440; return String(m / 60 | 0).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0") }
const byTime = () => [...SC.slots].sort((a, b) => a.h - b.h)
const lookAt = h => { const s = byTime(); let r = s[s.length - 1]; for (const q of s) if (q.h <= h + 1e-6) r = q; return r }, nextAt = h => { const s = byTime(); return s.find(q => q.h > h + 1e-6) || s[0] }
const lookOf = s => s && LOOKS[s.look], nowLook = () => LOOKS[S.used] || LOOKS[order[0]]
const degOf = h => 90 + h * 15, hOf = d => (((d - 90) / 15) % 24 + 24) % 24
VIEW.schedule = v => {
  v.append(el("div.hero", {}, el("div.info"), el("div.picw", {}, el("div.dial", { "data-pic": true, tabindex: 0, role: "slider", "aria-label": "Time of day", "aria-valuemin": 0, "aria-valuemax": 24, "aria-valuenow": 0 }))))
  const d = $(".dial", v), at = e => { const a = boxOf(app); return [e.clientX - a.left, e.clientY - a.top] }, ang = e => { const [x, y] = at(e); return Math.atan2((y - SC.g.y) / SC.g.q, x - SC.g.x) * 180 / Math.PI }
  let drag = null, moved = false
  d.addEventListener("pointerdown", e => {
    const [px, py] = at(e); drag = SC.on && SC.slots.find(s => { const [x, y] = onRing(SC.g.x, SC.g.y, SC.g.r, SC.g.r * SC.g.q, 0, degOf(s.h)); return Math.hypot(px - x, py - y) < 26 }) || "moon"
    d.setPointerCapture(e.pointerId); if (drag === "moon") scrub(hOf(ang(e)))
  })
  d.addEventListener("pointermove", e => { if (!drag) return; const h = hOf(ang(e)); if (drag === "moon") scrub(h); else { drag.h = Math.round(h * 12) / 12 % 24; moved = true; clearTimeout(SC.save); fillSchedule(); Stage.dirty = true } })
  const up = () => { if (drag === "moon") settle(); else if (moved) scheduleChanged(); drag = null; moved = false }; d.addEventListener("pointerup", up); d.addEventListener("pointercancel", up)
  d.addEventListener("keydown", e => { const s = { ArrowRight: .25, ArrowUp: .25, ArrowLeft: -.25, ArrowDown: -.25 }[e.key]; if (s) { e.preventDefault(); scrub(((SC.at ?? nowH()) + s + 24) % 24); clearTimeout(SC.t); SC.t = setTimeout(settle, 1600) } })
}
ENTER.schedule = async () => {
  Stage.layer("schedule", paintDay); Stage.only("schedule"); Stage.moon = null; SC.slots = SC.slots.filter(lookOf); fillSchedule(); if (!REDUCED) { SC.at = (nowH() + 15) % 24; settle() }
  clearInterval(SC.clock); SC.clock = setInterval(() => { if (SC.at == null) { words(); Stage.dirty = true } }, 5000)
  if (SC.save) return
  const d = await ask("schedule"); if (d && !SC.save) { takeSchedule(d); if (S.view === "schedule") { fillSchedule(); Stage.dirty = true } }
}
LEAVE.schedule = () => { clearInterval(SC.clock); if (SC.save) saveSchedule() }
RESIZE.schedule = () => fillSchedule()
// times whose look was deleted are left out
function takeSchedule(d) { SC.ready = true; SC.on = d.enabled; SC.slots = d.slots.filter(s => LOOKS[s.preset]).map(s => { const [h, m] = s.time.split(":").map(Number); return { h: h + m / 60, look: s.preset } }) }
// every change is saved a moment later, and a dragged or typed time when it is final: the desktop follows
function scheduleChanged() { fillSchedule(); Stage.dirty = true; saveSoon(700) }
function saveSoon(ms) { clearTimeout(SC.save); SC.save = setTimeout(saveSchedule, ms) }
async function saveSchedule() {
  clearTimeout(SC.save); SC.save = null
  const r = await ask("schedule_save", { enabled: SC.on && SC.slots.length > 0, slots: byTime().map(s => ({ time: hm(s.h), preset: s.look })) })
  if (LOOKS[r?.due]) switchNow(r.due)
}
// the change counts for this moment as well, so the desktop changes now and not only at the next time
async function switchNow(k) {
  SC.due = k; if (SC.turning) return; SC.turning = true
  while (SC.due) {
    if (S.busy) { await new Promise(r => setTimeout(r, 300)); continue }
    const k = SC.due, name = LOOKS[k].name, wait = toast(`Switching to ${name}…`, null, null, true); SC.due = null; S.busy = k; S.step = ["Switching to it", "Your schedule has it on now"]
    if (S.view === "looks") fillInfo()
    const h = await ask("schedule_now"); S.busy = null; wait(); if (!h) { refresh(); continue }
    S.usedId = h.used; await newHome(h); if (S.view === "schedule") fillSchedule(); if (SC.due === h.used) SC.due = null; if (SC.due) continue
    toast(h.used === k ? `${name} is on now.` : h.outside ? `The schedule waits while ${h.outside.name} is in use.` : `${name} could not be switched on.`)
  }
  SC.turning = false
}
function scrub(h) { SC.at = h; Stage.dirty = true; words() }
function settle() { const a = SC.at; if (a == null) return; let d = nowH() - a; if (d > 12) d -= 24; if (d < -12) d += 24; const t0 = performance.now(), hook = now => { const u = clamp((now - t0) / 900); SC.at = ((a + d * ease(u)) % 24 + 24) % 24; if (u >= 1) { SC.at = null; Stage.hooks.splice(Stage.hooks.indexOf(hook), 1) } words(); return true }; Stage.hooks.push(hook) }
let lastWords = ""
function words() {
  const h = SC.at ?? nowH(), wide = S.size === "wide", L = lookOf(lookAt(h)), n = nextAt(h), key = [hm(h), S.size, SC.on, L?.name, SC.slots.length, n && hm(n.h)].join(); if (key === lastWords) return
  lastWords = key; $(".v-schedule .big")?.replaceChildren(nameCanvas(hm(h), wide ? 350 : 300, wide ? 128 : 96)); $(".dial")?.setAttribute("aria-valuenow", h.toFixed(2)); $(".dial")?.setAttribute("aria-valuetext", hm(h))
  const s = $(".v-schedule .about"); if (!s) return
  s.textContent = !SC.on ? "Your look only changes when you change it." : !L ? "Add a time, and a look for it." : SC.slots.length === 1 ? `${L.name} comes on every day at ${hm(n.h)}.` : `${L.name} until ${hm(n.h)}, then ${lookOf(n).name}.`
}
function fillSchedule() {
  const presets = order.filter(o => o !== OUT)
  const rows = byTime().map(s => {
    const cv = el("canvas"), L = lookOf(s), c = fit(cv, 72, 41), draw = () => c.drawImage(mini(L), 0, 0, 72, 41); draw(); if (L.wall && !wallPic(L.wall)) loadSmall(L.wall).then(draw)
    return el("div.slot", { "aria-current": lookAt(nowH()) === s }, cv, el("button.tm", { "aria-label": `Time for ${L.name}`, onclick: e => timePop(e.currentTarget, s) }, hm(s.h)),
      select(presets.map(k => [k, LOOKS[k].name]), s.look, k => { s.look = k; scheduleChanged() }, { pic: k => planet(LOOKS[k].world, 9), label: "Look" }),
      btn("", () => { SC.slots.splice(SC.slots.indexOf(s), 1); scheduleChanged() }, { cls: "round s plain rm", ic: "close", title: "Remove" }))
  })
  const add = () => { const busy = h => SC.slots.some(s => Math.abs(s.h - h) < .02), hour = [7, 17, 21, 12, 15, 10, 22, 5, 8, 2, 18, 23, 20, 9, 14].find(h => SC.slots.every(s => Math.abs(s.h - h) > .75)) ?? [...Array(96)].map((_, i) => i / 4).find(h => !busy(h)); if (hour == null) return
    const used = SC.slots.map(s => s.look); SC.slots.push({ h: hour, look: presets.find(k => !used.includes(k)) || presets[0] }); scheduleChanged() }
  $(".v-schedule .info").replaceChildren(el("div.words", {}, el("div.big"), el("p.about")),
    el("div.set", {}, field("Change with the time of day", toggle(SC.on, v => { SC.on = v; if (v && !SC.slots.length) add(); else scheduleChanged() }, "Change with the time of day")),
      el("div.slots" + (SC.on ? "" : ".off"), {}, rows, presets.length > 0 && el("button.slot.new", { onclick: add }, el("span", {}, ico("plus", 18)), "Add a time"))),
    el("p.sub", "Panels, fonts and sounds stay as they are." + (S.used === OUT && SC.on ? " It waits while a look from another program is in use." : "")))
  $(".v-schedule .slots").inert = !SC.on; lastWords = ""; words(); app.dataset.sc = SC.on
}
function timePop(a, s) { popover(a, () => { const inp = el("input.inp", { type: "time", value: hm(s.h), "aria-label": "Time" }); inp.addEventListener("input", () => { const [h, m] = inp.value.split(":").map(Number); if (h >= 0) { s.h = h + m / 60; Stage.dirty = true; a.textContent = hm(s.h); lastWords = ""; words(); saveSoon(5000) } }); inp.addEventListener("keydown", e => e.key === "Enter" && closePop()); return el("div", { style: "padding:6px" }, inp) }, { w: 170, closed: () => { if (SC.save) scheduleChanged() } }) }
STAGE.schedule = P => { const r = Math.min(P.w * .42, P.h * .40, P.w/2 - 60); SC.g = { x: P.x + P.w / 2, y: P.y + P.h / 2, r, q: .94 }; return { pic: { x: P.x + P.w / 2 - r * .5, y: P.y + P.h / 2 - r * .28, w: r, h: r * .5625, r: 40, a: 0 }, orbit: { cx: P.x + P.w / 2, cy: P.y + P.h / 2, rx: r, ry: r * .94, tilt: 0, a: 0 } } }
function paintDay(c, a) {
  const g = SC.g; if (!g) return; const h = SC.at ?? nowH(), th = degOf(h) * Math.PI / 180, z = Math.sin((h - 6) / 12 * Math.PI), W = WORLDS[(SC.on && lookOf(lookAt(h)) || nowLook())?.world || "none"], night = clamp(.5 - z), R = g.r * .6 * (.9 + .1 * a), cell = Math.max(5, R / 21)
  c.save(); const glow = c.createRadialGradient(g.x, g.y, R * .6, g.x, g.y, g.r * 1.55); glow.addColorStop(0, rgba(W.glow, .3 * a)); glow.addColorStop(1, rgba(W.glow, 0)); c.fillStyle = glow; c.fillRect(g.x - g.r * 1.6, g.y - g.r * 1.6, g.r * 3.2, g.r * 3.2)
  // a quiet dot field behind, brighter toward the moon
  const mx = g.x + Math.cos(th) * g.r, my = g.y + Math.sin(th) * g.r * g.q, p = 15, F = g.r * 1.42; for (let y = -Math.ceil(F / p) * p; y < F; y += p) for (let x = -Math.ceil(F / p) * p; x < F; x += p) { const d = Math.hypot(x, y); if (d > F || d < R + 6) continue; const m = Math.hypot(g.x + x - mx, g.y + y - my), q = (1 - d / F) * .5 + .75 * clamp(1 - m / (g.r * .8)) ** 2; if (q < .03) continue; c.fillStyle = rgba(mix("#3a4778", W.ring, clamp(1 - m / (g.r * .8)) * .55), q * a); c.beginPath(); c.arc(g.x + x, g.y + y, .6 + 1.9 * q, 0, TAU); c.fill() }
  c.globalAlpha = a; drawPlanet(c, g.x, g.y, R, { ...W, body: W.body.map((b, i) => mix(b, "#0a0d18", night * (.45 + i * .15))), L: [Math.cos(th) * .85, Math.sin(th) * .85, .15 + .42 * z], cell, halo: 0, noring: true })
  // the day: one dot for every ten minutes, in the colours of the look that is on
  const N = 144, live = SC.on && SC.slots.length; for (let i = 0; i < N; i++) { const t = i / 6, [x, y] = onRing(g.x, g.y, g.r, g.r * g.q, 0, degOf(t)), col = live ? WORLDS[lookOf(lookAt(t)).world].ring : "#4b5786", hour = i % 6 === 0; c.fillStyle = col; c.globalAlpha = a * (hour ? 1 : .72); c.beginPath(); c.arc(x, y, Math.max(1, g.r / 130) * (hour ? 1.45 : .85), 0, TAU); c.fill() }
  c.globalAlpha = a; if(g.r > 128) [0, 6, 12, 18].forEach(t => { const [x, y] = onRing(g.x, g.y, g.r - 30, g.r * g.q - 28, 0, degOf(t)); label(c, String(t).padStart(2, "0"), x, y + 5, 13.5, "#8792b3", { w: 500, al: "center" }) })
  if (SC.on) for (const s of SC.slots) { const [x, y] = onRing(g.x, g.y, g.r, g.r * g.q, 0, degOf(s.h)), u = Math.cos(degOf(s.h) * Math.PI / 180), v = Math.sin(degOf(s.h) * Math.PI / 180), L = lookOf(s), q = Math.max(13, g.r * .062); c.fillStyle = "#0e1220"; c.beginPath(); c.arc(x, y, q * 1.5, 0, TAU); c.fill(); drawPlanet(c, x, y, q, { ...WORLDS[L.world], halo: 0, noring: true, cell: q * .27 })
    if(g.r < 86 || SC.slots.length > 5) continue; const al = u > .3 ? "left" : u < -.3 ? "right" : "center", X = x + (u > .3 ? q + 13 : u < -.3 ? -q - 13 : 0), Y = y + (Math.abs(u) <= .3 ? (v > 0 ? q + 24 : -q - 26) : 0); c.globalAlpha = a; label(c, L.name, X, Y - 1, 14, "#f4f6fb", { w: 600, al, max: 60 }); label(c, hm(s.h), X, Y + 16, 13.5, "#8792b3", { w: 450, al }) }
  drawMoon(c, mx, my, Math.max(8, g.r * .036)); c.restore()
}
