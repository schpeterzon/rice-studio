// ---------------------------------------------------------------- live wallpaper: the moving scenes, and your own pictures and videos
// what is picked: S.scene is a scene's key, the folder of a converted picture, or the path of a video
const LV = { s: { size: 16, media_size: 10, fps: 30, auto: 0, audio: false, color: "source" }, now: {}, media: [], screen: null, thumbs: {}, data: {}, changed: false }
const AUTO = [[0, "Never"], [60, "Every minute"], [300, "Every 5 minutes"], [900, "Every 15 minutes"]], TINTED = [["source", "Original"], ["green", "Green terminal"], ["amber", "Amber"], ["ice", "Ice blue"], ["mono", "Black and white"], ["sunset", "Sunset"]]
const isScene = k => S.scenes.some(s => s[0] === k), mediaOf = k => LV.media.find(m => m.id === k), baseName = p => p.split("/").pop().replace(/\.[^.]+$/, "")
function sceneInfo(k) {
  const s = S.scenes.find(q => q[0] === k), m = mediaOf(k); if (s) return { kind: "scene", name: s[1], about: s[2] }
  return m ? { kind: "anim", name: m.name, about: "Your own, in moving characters. Your pointer drags through it like water." } : { kind: "video", name: baseName(k), about: "Plays as it is, in a loop and without sound." }
}
const onDesktop = k => Object.values(LV.now).includes(k), anyOn = () => Object.keys(LV.now).length > 0
const videos = () => [...new Set([...Object.values(LV.now), LV.s.last_video].filter(k => k && k !== "gone" && !isScene(k) && !mediaOf(k)))]
VIEW.live = v => {
  v.classList.add("v-shelf"); const pic = el("div.pic", { "data-pic": true }), at = e => { const r = boxOf(pic); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height] }
  pic.addEventListener("pointermove", e => LV.eng?.pointer(...at(e))); pic.addEventListener("pointerleave", () => LV.eng?.leave()); pic.addEventListener("pointerdown", e => LV.eng?.click(...at(e)))
  v.append(el("div.hero", {}, el("div.info"), el("div.picw", {}, pic)), el("div.shelf", {}, el("div.shead", {}, el("h2", "Scenes")), el("div.row", { role: "listbox" }))); S.scene = S.scenes[0][0]; fillScenes(); fillLive()
}
ENTER.live = async instant => {
  showScene(instant); thumbs(); const first = !LV.ready, d = await ask("live"); if (!d) return
  takeLive(d); LV.ready = true; const k = Object.values(LV.now).find(q => q !== "gone"); if (first && k && S.view === "live") return pickScene(k, true)
  if (!isScene(S.scene) && !mediaOf(S.scene) && !videos().includes(S.scene)) return pickScene(S.scenes[0][0])
  fillScenes(); fillLive(); LV.eng?.size(LV.s.size); LV.eng?.charSize(mediaSize()); Stage.moon = onDesktop(S.scene) ? 42 : null
}
LEAVE.live = () => { Stage.live = null; Stage.unfreeze(); clearTimeout(LV.save); if (LV.save) saveLive() }
RESIZE.live = () => fillLive()
CARDS.live = () => fillScenes()
function takeLive(d) { LV.s = d.settings; LV.now = d.now; LV.media = d.media; LV.screens = d.screens; if (LV.screen != null && !d.screens.some(s => s.i === LV.screen)) LV.screen = null }
function setLive(k, v) { LV.s[k] = v; clearTimeout(LV.save); LV.save = setTimeout(saveLive, 500); if (onDesktop(S.scene) && !LV.changed) { LV.changed = true; fillActs() } }
function saveLive() { LV.save = null; ask("live_settings", LV.s) }

// your own pictures are shown at the size their characters have on the screen: the picture here is 720 high
function mediaSize(v = LV.s.media_size) { const q = LV.screens || S.screens, s = q.find(s => s.i === LV.screen) || q.find(s => s.i === 0) || q[0]; return v * 720 / (s?.h || 1080) }

// ---- the row of scenes
function sceneCard(k, name, cv, sub) { const on = onDesktop(k); return el("button.card", { role: "option", "aria-selected": S.scene === k, "data-k": k, onclick: () => pickScene(k) }, el("span.th", {}, cv), el("span.cap", {}, on && el("i.moon"), el("span", {}, el("b", name), (on || sub) && el("small", on ? "On your desktop" : sub)))) }
function mediaThumb(m) { const cv = el("canvas"), c = fit(cv, 208, 117), draw = () => { const im = IMG["s:" + m.thumb]; c.fillStyle = "#04050a"; c.fillRect(0, 0, 208, 117); if (im) cover(c, im, 0, 0, 208, 117) }; draw(); if (m.thumb) loadSmall(m.thumb).then(draw); return cv }
// a fresh canvas for every card: WebKitGTK shows a canvas that is put in the page a second time as empty
function sceneThumb(k) { const cv = el("canvas", { width: 416, height: 234 }); if (LV.thumbs[k]) cv.getContext("2d").drawImage(LV.thumbs[k], 0, 0); return cv }
function videoThumb() { const cv = el("canvas"); playSign(fit(cv, 208, 117), 208, 117); return cv }
// a video can't be shown here: a play sign in dots stands for it
function playSign(c, w, h) { const g = w / 46, n = Math.ceil(w / g), m = Math.ceil(h / g); c.fillStyle = "#080a12"; c.fillRect(0, 0, w, h); for (let j = 0; j <= m; j++) for (let i = 0; i <= n; i++) { const x = (i + .5) * g, y = (j + .5) * g, u = (x - w / 2) / (h * .2), v = (y - h / 2) / (h * .2), inside = u > -.8 && Math.abs(v) < (1.25 - u) * .56; c.fillStyle = inside ? mix("#ff6b4a", "#ffd0b8", clamp(.5 - v * .5)) : "#27304f"; c.beginPath(); c.arc(x, y, g * (inside ? .4 : .13), 0, TAU); c.fill() } }
function fillScenes() {
  const row = $(".v-live .row"), left = row.scrollLeft
  row.replaceChildren(el("button.card.add", { onclick: () => ownDialog() }, el("span.th", {}, ico("plus", 24)), el("span.cap", {}, el("span", {}, el("b", "Your own"), el("small", "Picture or video")))),
    ...videos().map(k => sceneCard(k, baseName(k), videoThumb(), "Video")), ...LV.media.map(m => sceneCard(m.id, m.name, mediaThumb(m), "Yours")),
    ...S.scenes.map(([k, n]) => sceneCard(k, n, sceneThumb(k))))
  row.scrollLeft = left
  if (fillScenes.sel !== S.scene) requestAnimationFrame(() => { if (row.clientWidth) { fillScenes.sel = S.scene; $("[aria-selected=true]", row)?.scrollIntoView({ block: "nearest", inline: "nearest" }) } })
}
let thumbing = false
function thumbs() {
  if (thumbing) return; thumbing = true; const cv = canvas(1, 1), e = AsciiEngine(cv, { w: 416, h: 234, size: 8, still: 1, min: 8 }), todo = S.scenes.map(s => s[0]); let i = 0, k
  const step = () => { if (!i) { k = todo.shift(); if (!k) return; e.set(k) } const t = performance.now(), limit = k === "ember" || k === "valley" || k === "rain" ? 22 : 8; while (i < limit && performance.now() - t < 14) { e.frame(30000 + i * 60); i++ } if (i >= limit) { i = 0; const t = LV.thumbs[k] = canvas(416, 234); t.getContext("2d").drawImage(cv, 0, 0, 416, 234); $(`.v-live .card[data-k="${k}"] canvas`)?.getContext("2d").drawImage(t, 0, 0) } setTimeout(step, S.view === "live" ? 5 : 24) }; step()
}

// ---- the words and settings on the left
function fillLive() {
  const k = S.scene, { kind, name, about } = sceneInfo(k), wide = S.size === "wide", s = LV.s, sub = LV.screens?.length > 1
  const list = (a, v) => a.some(q => q[0] === v) ? a : [...a, [v, `Every ${Math.round(v / 60)} minutes`]]
  $(".v-live .info").replaceChildren(el("div.words", {}, nameCanvas(name, wide ? 350 : 300, wide ? 104 : 76), el("p.about", about)), el("div.set", {},
    kind === "scene" && field("Character size", slider(s.size, 8, 40, 1, x => { LV.eng?.size(x); setLive("size", x) }, { fmt: x => x + " px", w: 132, label: "Character size" })),
    kind === "anim" && field("Character size", slider(s.media_size, 4, 40, 1, x => { LV.eng?.charSize(mediaSize(x)); setLive("media_size", x) }, { fmt: x => x + " px", w: 132, label: "Character size" }), mediaOf(k).lost && "No finer detail without the original file"),
    kind === "anim" && field("Colours", select(TINTED, s.color, x => { LV.eng?.tint(x); setLive("color", x) }, { label: "Colours" })),
    kind === "scene" && field("Change scene", select(list(AUTO, s.auto), s.auto, x => setLive("auto", x), { label: "Change scene" })),
    kind !== "video" && field("Frame rate", slider(s.fps, 10, 60, 5, x => setLive("fps", x), { fmt: x => x + " fps", w: 132, label: "Frame rate" })),
    kind !== "video" && field("Moves with sound", toggle(s.audio, x => setLive("audio", x), "Moves with sound"), "From your default audio input"),
    sub && field("Show it on", select([["all", "All screens"], ...LV.screens.map(q => [String(q.i), q.label])], LV.screen == null ? "all" : String(LV.screen), x => { LV.screen = x === "all" ? null : +x }, { label: "Show it on" }))), el("div.acts"))
  fillActs()
}
function fillActs() {
  const k = S.scene, on = onDesktop(k), own = !isScene(k)
  $(".v-live .acts").replaceChildren(...[on && !LV.changed ? null : btn(on ? "Update the wallpaper" : "Use as wallpaper", useScene, { cls: "hot" }), anyOn() && btn("Turn it off", liveOff),
    own && mediaOf(k) && btn("", e => popover(e.currentTarget, () => el("div", {}, item("trash", "Delete…", () => deleteMedia(mediaOf(k)), { bad: 1 }))), { cls: "round", ic: "more", title: "More" })].filter(Boolean))
  if (LV.busy) $$(".v-live .acts button").forEach(b => b.disabled = true)
}
async function liveWork(words, name, ...args) {
  if (LV.busy || S.busy) return null
  if (LV.save) { clearTimeout(LV.save); LV.save = null }
  LV.busy = true; fillActs(); const wait = toast(words, null, null, true), d = await ask(name, ...args); wait(); LV.busy = false
  if (d) { takeLive(d); LV.changed = false }
  if (S.view === "live") { Stage.moon = onDesktop(S.scene) ? 42 : null; Stage.dirty = true; fillScenes(); fillActs() }
  return d
}
async function useScene() {
  const k = S.scene, { kind, name } = sceneInfo(k), back = Object.values(LV.now).find(q => q !== "gone")
  const d = await liveWork("Setting it up…", "live_use", kind, k, LV.s, LV.screen); if (!d) return
  toast(kind === "scene" || kind === "anim" ? `${name} is moving on your desktop.` : `${name} is playing on your desktop.`, back === k ? null : "Undo", () => back ? liveWork("Going back…", "live_use", sceneInfo(back).kind, back, LV.s, LV.screen) : liveOff())
  setTimeout(checkLook, 1200)
}
async function liveOff() { if (await liveWork("Going back to your picture…", "live_off")) { toast("Your picture wallpaper is back."); setTimeout(checkLook, 1200) } }
async function deleteMedia(m) {
  if (!await yesNo(`Delete ${m.name}?`, ["The converted copy is removed. The file it was made from stays.", onDesktop(m.id) && "It's on your desktop now, so your picture wallpaper comes back."].filter(Boolean), "Delete", { bad: true, no: "Keep it" })) return
  const on = onDesktop(m.id), d = await ask("live_delete", m.id); if (!d) return
  takeLive(d); delete LV.data[m.id]; pickScene(S.scenes[0][0], true); fillScenes(); toast(on ? `${m.name} is deleted. Your picture wallpaper is back.` : `${m.name} is deleted.`); if (on) setTimeout(checkLook, 1200)
}
function pickScene(k, show) {
  S.scene = k; LV.changed = false; $$(".v-live .card").forEach(c => c.setAttribute("aria-selected", c.dataset.k === k)); fillLive(); showScene()
  if (show) { fillScenes(); $(".v-live .card[aria-selected=true]")?.scrollIntoView({ block: "nearest", inline: "center" }) }
}

// ---- the scene itself, running in the picture
const tinyCv = canvas(32, 18), midCv = canvas(160, 90)
function sceneTint() { const m = midCv.getContext("2d"), g = tinyCv.getContext("2d", { willReadFrequently: true }); m.drawImage(LV.cv, 0, 0, 160, 90); g.drawImage(midCv, 0, 0, 32, 18); const d = g.getImageData(0, 0, 32, 18).data; if (!LV.tint) LV.tint = new Uint8ClampedArray(d.length); for (let i = 0; i < d.length; i++) LV.tint[i] = LV.tint[i] * .8 + Math.min(255, d[i] * 1.9 + 16) * .2; return LV.tint }
// the converted picture k, for the engine; the last few stay in memory
async function mediaData(k) {
  if (LV.data[k]) return LV.data[k]
  const t = await ask("live_frames", k); if (!t) return null
  const a = JSON.parse(t.slice(t.indexOf("] = ") + 4, t.lastIndexOf(";"))); for (const q of Object.keys(LV.data).slice(0, -1)) delete LV.data[q]
  return LV.data[k] = a
}
function showScene(instant) {
  const k = S.scene, { kind } = sceneInfo(k), L = nowLook(), ratio = clamp((S.screens.find(s => s.i === 0) || S.screens[0])?.ratio || 16 / 9, 1, 3.6), W = Math.round(720 * ratio)
  if (!LV.eng || LV.cv.width !== W) { LV.cv = canvas(W, 720); LV.eng = AsciiEngine(LV.cv, { w: W, h: 720, size: LV.s.size }) }
  const e = LV.eng; e.size(LV.s.size); e.charSize(mediaSize()); e.tint(LV.s.color); LV.tint = null; setRatio(ratio); Stage.live = null
  if (kind === "scene") { e.set(k); const t = performance.now(); for (let i = 6; i > 0; i--) e.frame(t - i * 40) }
  else playSign(LV.cv.getContext("2d"), W, 720)
  if (kind === "anim") { const c = LV.cv.getContext("2d"), m = mediaOf(k), im = IMG["s:" + m.thumb]; c.fillStyle = "#04050a"; c.fillRect(0, 0, W, 720); if (im) cover(c, im, 0, 0, W, 720) }
  for (let i = 0; i < 12; i++) sceneTint()
  Stage.show((c, w, h) => paintDesktop(c, w, h, L, { scene: LV.cv, noWindows: true }), { tint: LV.tint, ring: "#ff6b4a", instant }); Stage.moon = onDesktop(k) ? 42 : null
  const play = () => { let last = 0, n = 0; Stage.live = now => { if (now - last < 1000 / LV.s.fps - 4) return; last = now; if (LV.s.audio) e.sound(.35 + .35 * Math.sin(now / 170) ** 8); e.frame(now); if (++n % 4 === 0) sceneTint(); Stage.render() } }
  if (kind === "scene") play()
  if (kind === "anim") mediaData(k).then(async a => { if (!a || S.scene !== k || S.view !== "live") return; await e.media(a); if (S.scene === k && S.view === "live") play() }).catch(x => console.warn(x.message))
}

// ---- your own picture as moving characters
function asciiPic(im, w, h, tint) {
  const cv = el("canvas"), c = fit(cv, w, h), fs = 6.4, cw = fs * .6, ch = fs * 1.12, nx = Math.ceil(w / cw), ny = Math.ceil(h / ch), t = canvas(nx, ny), g = t.getContext("2d", { willReadFrequently: true }); cover(g, im, 0, 0, nx, ny); const d = g.getImageData(0, 0, nx, ny).data, R = " .:-=+*#%@"; c.fillStyle = "#04050a"; c.fillRect(0, 0, w, h); c.font = `${fs}px ${MONO}`
  const T = { green: ["#00280f", "#28c85a", "#d2ffdc"], amber: ["#280f00", "#e68c14", "#ffebb4"], ice: ["#05142d", "#4696e6", "#e6f5ff"], mono: ["#1e1e1e", "#969696", "#fafafa"], sunset: ["#28053c", "#e6466e", "#ffdc8c"] }[tint]
  for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) { const i = (y * nx + x) * 4, l = clamp((.3 * d[i] + .59 * d[i + 1] + .11 * d[i + 2]) / 255 * 1.25); if (l < .06) continue; c.fillStyle = T ? l < .5 ? mix(T[0], T[1], l * 2) : mix(T[1], T[2], l * 2 - 1) : `rgb(${Math.min(255, d[i] * 1.35 + 14)},${Math.min(255, d[i + 1] * 1.35 + 14)},${Math.min(255, d[i + 2] * 1.35 + 14)})`; c.fillText(R[Math.min(9, l * 10 | 0)], x * cw, y * ch + fs * .9) } return cv
}
function ownDialog() {
  dialog(shut => {
    const w = Math.min(480, app.clientWidth - 88), h = w * 9 / 16, src = wallPic(nowLook()?.wall) || LV.cv, box = el("div.own", {}, asciiPic(src, w, h))
    const file = async (kind, then) => { const f = await ask("pick_file", kind); if (f) { shut(); then(f) } }
    return [box, el("h2", "Your own picture or video"), el("p", "It turns into moving characters, and your pointer drags through it like water. A video can also play as it is."),
      el("div.acts", {}, btn("Cancel", shut), btn("Play a video as it is…", () => file("video", async f => { if (S.view !== "live") return; LV.s.last_video = f.path; S.scene = f.path; fillScenes(); pickScene(f.path, true); useScene() })), btn("Turn into characters…", () => file("media", convertDialog), { cls: "hot" }))]
  }, { w: Math.min(560, app.clientWidth - 32) })
}
async function convertDialog(f) {
  const moving = /\.(gif|mp4|webm|mkv|mov|avi|m4v)$/i.test(f.name), o = { fps: 12, seconds: 10 }, still = !/\.(mp4|webm|mkv|mov|avi|m4v)$/i.test(f.name); if (still && f.pic) await loadSmall(f.pic, 960)
  dialog(shut => {
    const w = Math.min(480, app.clientWidth - 88), h = w * 9 / 16, im = still && IMG["s:" + f.pic], box = im && el("div.own", {}, asciiPic(im, w, h, LV.s.color)), inp = el("input.inp", { value: baseName(f.name), placeholder: "Name", "aria-label": "Name", maxlength: 40 }), num = (k, a, b, st, fmt, label) => slider(o[k], a, b, st, v => o[k] = v, { fmt, w: 150, label })
    const go = async () => {
      const name = inp.value.trim() || baseName(f.name); shut(); const wait = toast(moving ? "Converting… A long video takes a moment." : "Converting…", null, null, true)
      const d = await ask("live_convert", f.path, name, null, o.fps, o.seconds); wait(); if (!d) return
      takeLive(d); toast(`${name} is ready.`); if (S.view === "live" && mediaOf(d.made)) pickScene(d.made, true); else if (S.view === "live") fillScenes()
    }
    return [box, el("h2", "Turn it into characters"), inp, el("div", { style: "margin-top:14px" }, field("Colours", select(TINTED, LV.s.color, v => { setLive("color", v); if (im) box.replaceChildren(asciiPic(im, w, h, v)) }, { label: "Colours" })),
      moving && field("Frame rate", num("fps", 1, 30, 1, v => v + " fps", "Frame rate")), moving && field("Length", num("seconds", 1, 60, 1, v => v + " s", "Length in seconds"), "A longer one keeps less detail")),
      el("div.acts", {}, btn("Cancel", shut), btn("Convert", go, { cls: "hot" }))]
  }, { w: Math.min(536, app.clientWidth - 32) })
}
