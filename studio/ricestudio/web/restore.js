// ---------------------------------------------------------------- restore points: earlier desktops, one behind the other
// list: oldest first, the desktop as it is now comes last. Their looks are read one after the other, the picked one first.
const RS = { list: [], id: null, max: 25, looks: new Map(), now: null, run: 0 }
const NOW = { id: "now", now: true, day: "Today", t: "Now" }
WORLDS.none = { body: ["#4b5786", "#2f3963", "#1a2140", "#0e1328"], lo: "#262f55", hi: "#7583b8", ring: "#56639a", tilt: -14, glow: "#4b5786", L: [-.6, -.6, .5] }
const point = () => RS.list.find(p => p.id === RS.id) || NOW
const pointLook = p => p.now ? LOOKS[S.used] || RS.now || LOOKS[order[0]] : RS.looks.get(p.id)
const pointAt = d => RS.list[RS.list.indexOf(point()) - d]

VIEW.restore = v => {
  v.append(el("div.hero", {}, el("div.info"), el("div.picw", {}, el("div.pic", { "data-pic": true }))), el("div.timeline", {}, el("div.time", { role: "listbox", "aria-label": "Restore points" })))
  $(".timeline", v).addEventListener("wheel", e => { if (!e.deltaX) { e.preventDefault(); e.currentTarget.scrollLeft += e.deltaY } }, { passive: false })
  $(".time", v).addEventListener("keydown", e => { const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key], n = d && RS.list[RS.list.indexOf(point()) + d]; if (n) { e.preventDefault(); pickPoint(n.id); $(".pt[aria-selected=true]")?.focus({ preventScroll: true }) } })
  takePoints({ points: [], max: 25 }); fillPoints(); fillRestore()
}
ENTER.restore = async instant => {
  Stage.layer("restore", paintDepth); Stage.only("restore"); showPoint(instant); fillPoints(); fillRestore(); centerPoint()
  const d = await ask("points"); if (!d) return
  takePoints(d); RS.id = RS.list.at(-2)?.id || "now"
  if (S.view === "restore") { fillPoints(); fillRestore(); showPoint(); centerPoint(true) }
  readPoints()
}
RESIZE.restore = () => { fillPoints(); fillRestore() }

function takePoints(d) {
  RS.max = d.max; RS.list = [...d.points.map(p => { const at = new Date(p.at); return { ...p, date: at, t: clock(at), day: dayName(at) } }).reverse(), NOW]
  for (const id of RS.looks.keys()) if (!RS.list.some(p => p.id === id)) RS.looks.delete(id)
  if (!RS.list.some(p => p.id === RS.id)) RS.id = "now"
}
async function readPoints() {
  const mine = ++RS.run
  if (!LOOKS[S.used]) rice.call("outside_look").then(raw => { RS.now = ownLook(raw, "p:now"); if (S.view === "restore") { redrawPoint("now"); if (point().now) { fillRestore(); showPoint() } } }).catch(() => {})
  const left = RS.list.filter(p => !p.now && !RS.looks.has(p.id))
  while (left.length && mine === RS.run && S.view === "restore") {
    const at = RS.list.indexOf(point()); left.sort((a, b) => Math.abs(RS.list.indexOf(a) - at + .1) - Math.abs(RS.list.indexOf(b) - at + .1))
    const p = left.shift(), raw = await rice.call("point_look", p.id).catch(e => (console.warn(p.id, e.message), null)); if (!raw) continue
    RS.looks.set(p.id, ownLook(raw, "p:" + p.id)); if (S.view !== "restore") return
    redrawPoint(p.id); const d = RS.list.indexOf(point()) - RS.list.indexOf(p)
    if (d === 0) { fillRestore(); showPoint() } else if (d > 0 && d < 5) depthPics()
  }
}
// the wallpapers of the pictures further back
function depthPics() { for (let j = 0; j < 5; j++) { const p = pointAt(j), L = p && pointLook(p); if (L?.wall && !wallPic(L.wall)) loadSmall(L.wall).then(() => { Stage.dirty = true; if (j === 0 && S.view === "restore" && point() === p) Stage.render() }) } Stage.dirty = true }

const panelWords = L => {
  if (!L.panels) return "Panels stay as they are"
  if (!L.panels.length) return "No panels"
  const names = [...new Set(L.panels.map(p => p.at))]; return L.panels.length === 1 ? { top: "Panel at the top", bottom: "Panel at the bottom", left: "Panel on the left", right: "Panel on the right" }[names[0]] || "One panel" : `${L.panels.length} panels`
}
function fillRestore() {
  const p = point(), L = pointLook(p), box = $(".v-restore .info"), wide = S.size === "wide", f = (i, s) => el("div", {}, ico(i, 18), el("span", s))
  const why = p.now ? "This is your desktop." : `${p.day}. ${p.why.replace(/\.$/, "")}.`
  box.replaceChildren(el("div.words", {}, nameCanvas(p.t, wide ? 350 : 300, wide ? 112 : 84), el("p.about", why)),
    L ? el("div.facts", {}, f("wallpaper", L.wallName), f("look", !p.now && p.used ? `${p.used}, ${L.scheme}` : L.scheme), f("panels", panelWords(L)), f("terminal", L.raw ? "Your own kitty config" : `${L.termName || TERM[L.term].name}, ${L.font}`)) : el("div.facts"),
    p.now ? el("div.acts", {}, btn("Save a restore point", savePoint, { cls: "hot" }))
      : el("div.acts", {}, btn("Go back to this", () => backTo(p), { cls: "hot" }), btn("", () => keepPoint(p), { cls: "round" + (p.keep ? " lit" : ""), ic: "star", title: p.keep ? "Kept forever" : "Keep forever" }), btn("", e => pointMenu(e.currentTarget, p), { cls: "round", ic: "more", title: "More" })),
    el("p.sub", p.now ? "Before every change, one is saved for you." : p.keep ? "Kept forever." : p.needed ? "Kept while it is the way back to your own look." : `The newest ${RS.max} are kept. Star a point to keep it.`))
}
async function savePoint(e) {
  const b = e.currentTarget; b.disabled = true; const wait = toast("Saving a restore point…", null, null, true), d = await ask("point_now"); wait(); b.disabled = false; if (!d) return
  takePoints(d); toast("Restore point saved."); if (S.view === "restore") { RS.id = RS.list.at(-2)?.id || "now"; fillPoints(); fillRestore(); showPoint(); centerPoint(true); readPoints() }
}
async function keepPoint(p) { const d = await ask("point_keep", p.id, !p.keep); if (d) { takePoints(d); fillRestore(); fillPoints() } }
function pointMenu(a, p) {
  popover(a, () => el("div", {}, item("save", "Turn it into a look…", () => nameDialog("Turn it into a look", "", "Save", async v => {
    const r = await ask("point_save", p.id, v); if (!r) return
    go("looks"); await newHome(r.home, r.id); toast(`${r.name} is saved.`)
  })), !p.needed && el("hr"), !p.needed && item("trash", "Delete…", async () => {
    if (!await yesNo("Delete this restore point?", [`${p.day}, ${p.t}. ${p.why.replace(/\.$/, "")}.`, "You can't go back to it afterwards. Your desktop doesn't change."], "Delete", { bad: true, no: "Keep it" })) return
    const i = RS.list.indexOf(p), next = RS.list[i + 1] || NOW, d = await ask("point_delete", p.id); if (!d) return
    RS.id = next.id; takePoints(d); fillPoints(); fillRestore(); showPoint(); toast("The restore point is deleted.")
  }, { bad: 1 })))
}
function backTo(p) {
  if (S.busy) return toast("Wait until this look is applied.")
  const k = order.find(o => LOOKS[o].name === p.used) || S.used || order[0]
  run(k, () => rice.call("restore", p.id), () => `Your desktop is back to ${p.day === "Today" || p.day === "Yesterday" ? p.day.toLowerCase() : p.day}, ${p.t}.`)
}

// the time line is the lower arc of a very large orbit
const arcY = (u, h) => h * .2 + Math.sin(u * Math.PI) * h * .16
// a point has the planet of the look that was in use then
const pointWorld = p => { const k = !p.now && !p.look && order.find(o => o !== OUT && LOOKS[o].name === p.used); return k ? LOOKS[k].world : pointLook(p)?.world || "none" }
const pointPlanet = p => planet(pointWorld(p), 15, { noring: p.id !== RS.id && !p.now, moon: p.now ? 42 : null, pad: 1.8 })
function redrawPoint(id) { const b = $(`.pt[data-k="${CSS.escape(id)}"]`), p = RS.list.find(q => q.id === id); if (b && p) b.firstChild.replaceWith(pointPlanet(p)) }
function fillPoints() {
  $(".v-restore .time").replaceChildren(el("canvas"), ...RS.list.map(p => el("button.pt", { role: "option", "data-k": p.id, "aria-selected": p.id === RS.id, tabindex: p.id === RS.id ? 0 : -1, onclick: () => pickPoint(p.id), title: p.now ? "Your desktop now" : `${p.day}, ${p.t}. ${p.why}` }, pointPlanet(p), el("b", p.t), p.keep && ico("star", 13))))
  layPoints()
}
function layPoints() {
  const box = $(".v-restore .time"); if (!box?.offsetWidth) return
  const n = RS.list.length; box.style.minWidth = n * (S.size === "small" ? 43 : 66) + "px"
  const w = box.offsetWidth, h = box.offsetHeight, c = fit($("canvas", box), w, h), pad = S.size === "small" ? 26 : 44, days = []
  // few points stay close together, at the end of the line
  const gap = Math.min((w - pad * 2) / Math.max(1, n - 1), 150), at = i => (w - pad - gap * (n - 1 - i)) / w
  for (let x = 6; x < w - 4; x += 11) { const u = x / w; c.fillStyle = mix("#2a3357", "#8f9ccb", u); c.beginPath(); c.arc(x, arcY(u, h), 1.3 + 1.2 * u, 0, TAU); c.fill() }
  $$(".pt", box).forEach((b, i) => { const x = at(i) * w, d = RS.list[i].day; b.style.left = x + "px"; b.style.top = arcY(at(i), h) + "px"; if (days.at(-1)?.d === d) days.at(-1).z = x; else days.push({ d, a: x, z: x }) })
  $$(".day", box).forEach(d => d.remove()); for (const { d, a, z } of days) box.append(el("span.day", { style: `left:${a - 34}px;width:${z - a + 68}px` }, d))
}
function centerPoint(soft) { const b = $(".pt[aria-selected=true]"), wrap = $(".timeline"); if (b) wrap.scrollTo({ left: b.offsetLeft - wrap.clientWidth / 2, behavior: soft && !REDUCED ? "smooth" : "instant" }) }
function pickPoint(id) {
  const old = RS.id; if (old === id) return; RS.id = id
  $$(".pt").forEach(b => { const on = b.dataset.k === id; b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1 })
  redrawPoint(old); redrawPoint(id); fillRestore(); showPoint()
}
function showPoint(instant) {
  const p = point(), L = pointLook(p); if (!L) return
  setRatio(L.ratio); Stage.show((c, w, h) => paintDesktop(c, w, h, L), { tint: tintOf(L), ring: WORLDS[L.world].ring, instant }); Stage.moon = null; depthPics()
  loadBig(L.wall).then(fresh => { if (fresh && S.view === "restore" && point() === p) { Stage.tint = tintOf(L); Stage.render() } })
}
STAGE.restore = P => ({ orbit: { cx: P.x + P.w / 2, cy: P.y + P.h * .55, rx: P.w * .5, ry: P.h * .45, tilt: 9, a: 0 } })
function paintDepth(c, a) {
  const pic = Stage.pic
  for (let j = 4; j > 0; j--) {
    const p = pointAt(j), L = p && pointLook(p); if (!L) continue
    const z = 1 - j * .085, w = pic.w * z, h = pic.h * z, x = pic.x + pic.w / 2 - w / 2 + j * pic.w * .028, y = pic.y - j * pic.h * .074 * a
    c.save(); c.globalAlpha = a * (1 - j * .13); rr(c, x, y, w, h, 13); c.clip(); c.drawImage(mini(L), x, y, w, h); c.fillStyle = `rgba(11,13,19,${.28 + j * .15})`; c.fillRect(x, y, w, h); c.restore()
    c.globalAlpha = a * .8; rr(c, x + .5, y + .5, w - 1, h - 1, 13); c.strokeStyle = "rgba(200,212,255,.13)"; c.stroke(); c.globalAlpha = 1
  }
}
