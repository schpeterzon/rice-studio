// ---------------------------------------------------------------- customize: the rail turns into the parts of a look, the picture flies to what you change
const SECT = [["wallpaper", "Wallpaper"], ["look", "Look"], ["terminal", "Terminal"], ["prompt", "Prompt"], ["efetch", "Fetch"], ["panels", "Panels"]]
const PROMPTS = { minimal: ["Minimal", "Folder and git only"], lean: ["Lean", "One line with a logo"], informative: ["Informative", "User, git and language versions"], "two-line": ["Two lines", "The same, framed"] }
const TABS = [["hidden", "Hidden"], ["powerline", "Round"], ["slant", "Slanted"], ["fade", "Fading"], ["separator", "Plain"]]
const ACCENTS = ["#ff6b4a", "#ff8a3c", "#f2c97d", "#8fd6a4", "#5fd4c4", "#5ba7e8", "#7f9cf5", "#b8a5ff"]
// data: the preset as it will be saved. L: the same, drawn. ed: what Rice Studio says about it. ch: what this computer has to choose from.
const ED = { k: null, sec: "wallpaper", data: null, L: null, ed: null, ch: null, walls: [], cn: null, cam: null, dirty: false, target: "all", ask: 0, open: 0, tab: "themes" }
const whole = L => ({ x: 360 * L.ratio, y: 360, z: 1 })

async function edit(k, sec) {
  if (!LOOKS[k] || k === OUT) return
  sec = sec === "fetch" ? "efetch" : sec; if (!SECT.some(s => s[0] === sec)) sec = "wallpaper"
  Object.assign(ED, { k, sec, data: null, ed: null, L: { ...LOOKS[k] }, cam: whole(LOOKS[k]), dirty: false, target: "all", system: false, kept: null, saving: false, said: "", t: 0 })
  const n = ++ED.open; ++ED.ask; fillEdit(); go("edit")
  const d = await ask("edit_open", k); if (n !== ED.open || S.view !== "edit") return; if (!d) return go("looks")
  Object.assign(ED, { data: d.data, ed: d.ed, ch: d.choices, walls: d.walls, cn: d.corners, L: ownLook(d.look, "edit") }); fillEdit(); drawSubs(); showEdit(true); fly()
}
const secSub = k => {
  const L = ED.L, D = ED.data, f = D?.fetch, l = f?.logo
  return {
    wallpaper: () => L.wallName, look: () => L.scheme, terminal: () => L.raw ? "Your kitty config" : `${TERM[L.term].name}, ${L.size} pt`, prompt: () => PROMPTS[L.prompt]?.[0] || "Your zsh config",
    efetch: () => !D ? L.fetch ? "Part of this look" : "Not part of this look" : !f ? "Not part of this look" : !l ? "Your own config" : l.source === "text" ? `“${(l.text || "").split("\\n")[0]}”` : l.source === "shape" ? plain(S.fetchLists.shapes.find(s => s[0] === l.shape)?.[1] || "A shape") : l.source === "image" ? "Picture" : l.source === "none" ? "No logo" : "System logo",
    panels: () => !ED.ed ? L.panels ? "Part of this look" : "Left alone" : { theme: "From the theme", saved: "Saved" }[ED.ed.from] || "Left alone",
  }[k]()
}
function drawEditRail() {
  $(".rail").replaceChildren(el("button.backb", { onclick: () => leaveEdit(() => go("looks")) }, ico("back", 20), "Looks"),
    el("nav.nav.big", {}, ...SECT.map(([k, n]) => el("button", { "aria-current": ED.sec === k, title: n, onclick: () => sect(k), "data-k": k }, ico(k === "efetch" ? "fetch" : k), el("span", {}, n, el("small", secSub(k))))), el("i")))
  requestAnimationFrame(moonNav)
}
const drawSubs = () => $$(".nav.big small").forEach((s, i) => s.textContent = secSub(SECT[i][0]))
function sect(k) {
  if (k === ED.sec && ED.data) return fly(); ED.sec = k; $$(".nav button").forEach(b => b.setAttribute("aria-current", b.dataset.k === k)); moonNav()
  if (ED.target !== "all") { ED.target = "all"; editAsk({ wipe: true }) }
  fillEdit(); Stage.render(); fly()
}

// ---- the picture, and where the camera looks for each part
function camFor(sec) {
  const h = Stage.hit || {}, W = 720 * ED.L.ratio
  const box = (r, m, max) => { if (!r) return whole(ED.L); const z = Math.max(1, Math.min(max, W / (r[2] * m), 720 / (r[3] * m))); return { x: clamp(r[0] + r[2] / 2, W / 2 / z, W - W / 2 / z), y: clamp(r[1] + r[3] / 2, 360 / z, 720 - 360 / z), z } }
  return sec === "terminal" ? box(h.term, 1.14, 2) : sec === "prompt" ? box(h.prompt && [h.prompt[0] - 18, h.prompt[1] - 60, 470, h.prompt[3] + 110], 1, 2.7) : sec === "efetch" ? box(h.fetch, 1.1, 2.1) : whole(ED.L)
}
function fly() {
  const a = { ...ED.cam }, b = camFor(ED.sec), t0 = performance.now(), run = ED.run = {}; if (REDUCED) { ED.cam = b; return Stage.render() }
  const hook = now => {
    const off = () => Stage.hooks.splice(Stage.hooks.indexOf(hook), 1); if (ED.run !== run) { off(); return false }
    const u = clamp((now - t0) / 720), e = ease(u), z = Math.exp(Math.log(a.z) + (Math.log(b.z) - Math.log(a.z)) * e), q = Math.abs(b.z - a.z) > .01 ? (1 / z - 1 / a.z) / (1 / b.z - 1 / a.z) : e
    ED.cam = { x: a.x + (b.x - a.x) * q, y: a.y + (b.y - a.y) * q, z }; Stage.render(); if (u >= 1) off(); return true
  }
  Stage.hooks.push(hook)
}
const paintEdit = (c, w, h) => {
  const lock = ED.target === "lock"
  return paintDesktop(c, w, h, ED.L, { cam: ED.cam, noWindows: lock || (ED.sec === "wallpaper" && ED.cam.z < 1.02), noPanel: lock, reveal: FT.rev })
}
function showEdit(instant) {
  const L = ED.L; setRatio(L.ratio); Stage.show(paintEdit, { tint: tintOf(L), ring: L.ui.accent, instant })
  loadBig(L.wall).then(fresh => { if (fresh && S.view === "edit" && ED.L.wall === L.wall) { Stage.tint = tintOf(L); Stage.render() } })
}
// the same picture with a setting changed: the orbit and the light around it follow the colours too
function repaint() { Stage.ring = ED.L.ui.accent; Stage.tint = tintOf(ED.L); Stage.render() }
ENTER.edit = instant => { Stage.moon = null; Stage.unsaved = ED.dirty; showEdit(instant); fly() }
LEAVE.edit = () => { ED.run = FT.run = null; FT.rev = 1; ED.open++; ED.ask++; clearTimeout(ED.t); setDirty(false) }
RESIZE.edit = () => { if (ED.L) fillEdit() }
VIEW.edit = v => {
  v.classList.add("v-insp")
  const pic = el("div.pic", { "data-pic": true, onclick: e => {
    const r = pic.getBoundingClientRect(), C = ED.cam, k = r.height / 720 * C.z, x = (e.clientX - r.left - r.width / 2) / k + C.x, y = (e.clientY - r.top - r.height / 2) / k + C.y, h = Stage.hit || {}, inn = (b, m = 0) => b && x > b[0] - m && x < b[0] + b[2] + m && y > b[1] - m && y < b[1] + b[3] + m
    const W = 720 * ED.L.ratio, bar = bars(ED.L).some(p => { const t = thick(p) + (p.floating ? 16 : 0); return p.at === "top" ? y < t : p.at === "left" ? x < t : p.at === "right" ? x > W - t : y > 720 - t })
    sect(bar && ED.target !== "lock" ? "panels" : inn(h.prompt, 6) ? "prompt" : inn(h.fetch) ? "efetch" : inn(h.term) ? "terminal" : "wallpaper")
  } })
  v.append(el("div.left", {}, el("div.ehead"), el("div.picw", {}, pic), el("p.sub.tip", "Click a part of the picture to change it.")),
    el("div.insp", {}, el("div.scroll"), el("div.foot", {}, el("span.hint"), btn("Save", () => saveEdit()), btn("Save and apply", async () => { const k = ED.k; if (await saveEdit()) { go("looks"); pick(k); apply(k) } }, { cls: "hot" }))))
}

// ---- changes
function setDirty(on) { if (ED.dirty !== on) { ED.dirty = on; rice.call("dirty", on).catch(() => {}) } Stage.unsaved = on && S.view === "edit"; Stage.dirty = true; editFoot() }
function editFoot() {
  const f = $(".v-edit .foot"); if (!f) return
  $(".hint", f).textContent = ED.saving ? "Saving…" : ED.dirty ? "Not saved yet" : ED.said || ""; $$(".btn", f).forEach(b => b.disabled = !ED.data || !!ED.saving); $$(".btn", f)[0].disabled ||= !ED.dirty
}
// a setting changed. now: what the picture can show at once; the rest is drawn by Rice Studio a moment later
function touched(now, { re, wipe, play } = {}) {
  if (now) { Object.assign(ED.L, now); repaint() }
  ED.said = ""; setDirty(true); if (re) fillEdit(); drawSubs()
  clearTimeout(ED.t); ED.t = setTimeout(() => editAsk({ wipe, play }), 110)
}
async function editAsk({ wipe, play } = {}) {
  clearTimeout(ED.t); ED.t = 0; const n = ++ED.ask, d = await ask("edit_draw", ED.k, ED.data, ED.target)
  if (!d || n !== ED.ask || ED.t || S.view !== "edit") return     // a newer change is on its way
  drawn(d, wipe); if (play) replay(ED.data.fetch?.logo?.seconds, ED.data.fetch?.logo?.effect)
}
function drawn(d, wipe) {
  ED.ed = d.ed; ED.L = ownLook(d.look, "edit"); drawSubs(); const w = $(".v-edit .wname"); if (w) w.textContent = wallText()
  wipe ? showEdit() : repaint()
}
// changes that touch more than one setting are made by Rice Studio itself; the controls wait for them
async function editDo(what, value = null, { play, wipe = true, name = "edit_do" } = {}) {
  clearTimeout(ED.t); ED.t = 0; const n = ++ED.ask, box = $(".v-edit .insp"); box.inert = true
  const d = name === "edit_do" ? await ask(name, ED.k, ED.data, what, value, ED.target) : await ask(name, ED.k, ED.data); box.inert = false
  if (!d || n !== ED.ask || S.view !== "edit") return false
  ED.data = d.data; ED.said = ""; setDirty(true); drawn(d, wipe); fillEdit(); if (play) replay(ED.data.fetch?.logo?.seconds, ED.data.fetch?.logo?.effect); return true
}
async function saveEdit() {
  if (!ED.data || ED.saving) return false
  clearTimeout(ED.t); ED.t = 0; ED.saving = true; editFoot(); const k = ED.k, d = await ask("edit_save", k, ED.data, ED.system); ED.saving = false
  if (!d) { editFoot(); return false }
  ED.system = false; ED.said = "Saved"; setDirty(false); await newHome(d, k); if (S.view === "edit") editAsk(); return true
}
function leaveEdit(then) {
  if (!ED.dirty) return then()
  dialog(shut => [el("h2", `Keep your changes to ${ED.L.name}?`), el("p", "Your desktop hasn't changed yet. Only the look is saved."),
    el("div.acts", {}, btn("Discard", () => { shut(); setDirty(false); then() }), btn("Save", async () => { shut(); if (await saveEdit()) then() }, { cls: "hot" }))])
}
// the window is being closed with changes that are not saved
rice.on("closing", () => dialog(shut => [el("h2", `Save your changes to ${ED.L?.name || "this look"}?`), el("p", "Rice Studio closes afterwards."),
  el("div.acts", {}, btn("Keep editing", shut), btn("Don't save", () => { shut(); rice.call("close_now") }), btn("Save", async () => { shut(); if (await saveEdit()) rice.call("close_now") }, { cls: "hot" }))], { w: 480 }))

// ---- pieces of the panels on the right
const tile = (on, pic, name, go_, k) => el("button.tile", { "aria-pressed": !!on, "data-k": k ?? null, title: name || null, onclick: go_ }, el("span.th", {}, pic), name && el("b", name))
const picTile = (on, token, name, go_, k) => tile(on, token ? el("img", { src: picUrl(token, 304), loading: "lazy", decoding: "async", alt: "" }) : null, name, go_, k)
const markTiles = (box, k) => $$(".tile", box).forEach(t => t.setAttribute("aria-pressed", t.dataset.k === k))
function termPic(t) {
  const cv = el("canvas"), c = fit(cv, 96, 54); c.fillStyle = t.bg; c.fillRect(0, 0, 96, 54); c.fillStyle = t.accent; c.fillRect(10, 12, 7, 3); c.fillStyle = t.fg; c.fillRect(20, 12, 30, 3); c.fillStyle = t.c[8]; c.fillRect(10, 21, 44, 3)
  ;[1, 2, 3, 4, 5, 6].forEach((i, j) => { c.fillStyle = t.c[i]; c.beginPath(); c.arc(14 + j * 12.5, 40, 4, 0, TAU); c.fill() }); return cv
}
function promptPic(k) {
  const L = { ...ED.L, prompt: k }, t = TERM[L.term], ls = promptLines(L), two = ls.length > 1, cv = el("canvas"), c = fit(cv, 306, two ? 56 : 36), fs = 12.4, cw = fs * .6
  ls.forEach((l, i) => { const y = (two ? 22 : 23) + i * 18, x = cells(c, l, 2, y, cw, fs); if (i === ls.length - 1) { c.fillStyle = t.cursor; c.fillRect(x, y - fs * .9, cw, fs * 1.16) } }); return cv
}
// a list of what is installed; the current choice is in it even if it isn't installed here
function choose(items, cur, set, label, none) {
  const l = items.map(i => Array.isArray(i) ? i.slice(0, 2) : [i, i]); if (none) l.unshift(["", none]); if (cur && !l.some(i => i[0] === cur)) l.push([cur, cur, "Not installed here"])
  return select(l, cur || (none ? "" : l[0]?.[0]), k => set(k || null), { label, w: 260 })
}
const num = (v, a, b, st, fmt, label, set, w = 132) => slider(v, a, b, st, set, { fmt, w, label })
const px = x => x ? x + " px" : "None"
const ownFiles = (part, what) => el("div.own", {}, el("b", `This look carries your own ${what}`), el("p", "It is put back exactly as you saved it. To change it here, let Rice Studio make it instead."), btn("Let Rice Studio make it", () => editDo("generated", part), { cls: "s" }))
const wallText = () => {
  const w = ED.ed.walls, t = ED.target, all = w.all || "No wallpaper"
  return t === "all" ? all : t === "lock" ? w.lock || "Your own stays" : w[t] || `Same as all screens: ${all}`
}

const INSP = {
  wallpaper(D) {
    const W = D.desktop.wallpaper, t = ED.target, scr = ED.ch.screens, many = scr.length > 1, cur = t === "lock" ? D.desktop.lockscreen : t === "all" ? W.all : W.screens?.[t]
    const set = id => {
      if (t === "lock") D.desktop.lockscreen = id; else if (t === "all") { W.all = id; W.screens = {} } else if (id) (W.screens ||= {})[t] = id; else delete W.screens?.[t]
      markTiles($(".v-edit .scroll"), id); touched(null, { wipe: true, re: t !== "all" && t !== "lock" && !!id !== !!cur })
    }
    const to = k => { ED.target = k; fillEdit(); editAsk({ wipe: true }) }, places = [["all", many ? "All" : "Desktop"], ...(many ? scr.map((s, i) => [String(s.i), "Screen " + (i + 1)]) : []), ["lock", many ? "Lock" : "Lock screen"]]
    return [el("h1", "Wallpaper"), el("p.about.wname", wallText()), el("div.top", {}, places.length < 5 ? seg(places, t, to, { cls: "fill" }) : field("For", select(places, t, to, { label: "Which screen" }))),
      many && t !== "all" && t !== "lock" && cur && el("button.ownb", { onclick: () => set(null) }, ico("replay", 18), "Same as all screens"),
      el("button.ownb", { onclick: async () => { const f = await ask("pick_file", "picture"); if (f) set("file:" + f.path) } }, ico("plus", 20), "Your own picture"),
      ...ED.walls.map(([g, ws]) => group(g, el("div.tiles2", {}, ws.map(w => picTile(cur === w.id, w.pic, w.name, () => set(w.id), w.id)))))]
  },
  look(D) {
    const d = D.desktop, C = ED.ch, L = ED.L, th = C.themes.find(t => t[0] === d.global_theme), deco = d.decoration ? JSON.stringify(d.decoration) : null, keep = "Leave as it is"
    const set = (k, more) => v => { d[k] = v; touched(null, more) }
    const accent = c => { d.accent = c; touched({ ui: { ...ED.L.ui, ...(c && { accent: c }) } }, { re: true }) }, own = d.accent && !ACCENTS.includes(d.accent.toLowerCase())
    return [el("h1", "Look"), group("Start from a ready-made one", el("div.tiles3", {}, C.looks.map(([k, n, pic]) => picTile(ED.ed.look === k, pic, n, () => { const raw = [D.terminal, D.shell, D.fetch || {}].some(p => p.mode === "raw"); editDo("look", k, { play: true }).then(ok => ok && raw && toast("If you save, this look uses these settings instead of your own files.")) }, k))),
      el("p.sub", "Wallpaper, terminal, prompt and fetch. Everything below stays.")),
    group("Colours", field("Brightness", seg([["dark", "Dark"], ["light", "Light"]], ED.ed.mode, k => editDo("mode", k)), ED.ed.mode ? null : "Mixed right now. One click makes it match."),
      field("Colour scheme", choose(C.schemes, d.colorscheme, set("colorscheme"), "Colour scheme")),
      field("Accent", el("span.sub", d.accent ? "" : "From the colour scheme")),
      el("div.accs", { role: "radiogroup", "aria-label": "Accent colour" }, el("button.swa.auto", { role: "radio", title: "From the colour scheme", "aria-label": "From the colour scheme", "aria-checked": !d.accent, "aria-pressed": !d.accent, onclick: () => accent(null) }),
        ACCENTS.map(c => el("button.swa", { style: `--c:${c}`, role: "radio", "aria-label": c, "aria-checked": d.accent?.toLowerCase() === c, "aria-pressed": d.accent?.toLowerCase() === c, onclick: () => accent(c) })), (() => { const s = swatch(own ? d.accent : L.ui.accent, c => { d.accent = c; touched({ ui: { ...ED.L.ui, accent: c } }) }, "Your own colour"); s.classList.add("any"); s.setAttribute("aria-pressed", !!own); return s })())),
    group("Details", field("Global theme", choose(C.themes, d.global_theme, k => editDo("theme", k), "Global theme", "None"), "Fills in the parts below"),
      th?.[2] && field("Its panels", toggle(d.global_layout, v => { d.global_layout = v; touched(null, { re: true }) }, "Use the panels of the theme"), "They replace your panels and widgets"),
      field("Desktop style", choose(C.styles, d.plasma_style, set("plasma_style"), "Desktop style", keep)), field("Icons", choose(C.icons, d.icons, set("icons"), "Icons", keep)), field("Pointer", choose(C.cursors, d.cursor, set("cursor"), "Pointer", keep)),
      field("Window borders", choose(C.decorations.map(([k, n]) => [JSON.stringify(k), n]), deco, k => { d.decoration = k && JSON.parse(k); touched() }, "Window borders", keep))),
    group("Fonts, sounds and the rest", ED.ed.system ? el("div.facts2", {}, ED.ed.system.map(([a, b]) => el("div", {}, el("small", a), el("span", b)))) : el("p.sub", "Not part of this look. They stay as they are when you apply it."),
      el("button.ownb", { onclick: async () => { if (await editDo("system-take", null, { wipe: false })) ED.system = true } }, ico("save", 20), ED.ed.system ? "Take the ones I have now" : "Save the ones I have now"),
      ED.ed.system && el("div.end", {}, btn("Leave them out", () => { ED.system = false; editDo("system-drop", null, { wipe: false }) }, { cls: "s plain" })))]
  },
  terminal(D) {
    const t = D.terminal; if (t.mode === "raw") return [el("h1", "Terminal"), ownFiles("terminal", "kitty config")]
    const c = t.colors, C = ED.ch, set = (k, now, more) => v => { t[k] = v; touched(now && now(v), more) }, cn = ED.cn, fx = cn.state === "ready"
    const w = { ...(t.wobbly || C.now.wobbly) }, wob = (o, re) => { Object.assign(w, o); t.wobbly = { ...w }; touched(null, { re }) }
    const col = (k, n) => el("span.cw", {}, swatch(c[k] || c.color4, v => { c[k] = v; c.name = "Custom"; touched() }, n), el("small", n))
    return [el("h1", "Terminal"),
      group("Palette", el("div.tiles3", {}, C.palettes.map(p => tile(c.base === p.id && c.name !== "Custom", termPic(p), p.name, () => editDo("palette", p.id), p.id))), el("div.cws", {}, col("background", "Paper"), col("foreground", "Text"), col("accent", "Accent"), col("cursor", "Cursor"))),
      group("Text", field("Font", choose(C.fonts, t.font, set("font", v => ({ font: v })), "Font")), field("Size", num(t.size, 8, 24, .5, x => x + " pt", "Font size", set("size", v => ({ size: v })))),
        field("Pointer trail", toggle(t.cursor_trail !== false, set("cursor_trail"), "Pointer trail"), "The cursor glides behind"), field("Tabs", select(TABS, t.tabs || "powerline", set("tabs", v => ({ tabs: v })), { label: "Tabs" }))),
      group("Window", field("See-through", num(Math.round((1 - t.opacity) * 100), 0, 70, 1, x => x ? x + " %" : "No", "How see-through the window is", x => { t.opacity = +(1 - x / 100).toFixed(2); touched({ opacity: t.opacity }) })),
        field("Blur behind it", toggle(!!t.blur, v => { t.blur = v ? 24 : 0; touched({ blur: t.blur }, { re: true }) }, "Blur behind it")),
        !!t.blur && field("How much", num(t.kwin_blur ?? C.now.blur, 1, 15, 1, x => x, "Strength of the blur", set("kwin_blur")), "For all windows"),
        field("Space inside", num(t.padding, 0, 40, 1, px, "Space inside", set("padding", v => ({ pad: v })))),
        field("Title bar", toggle(t.titlebar, set("titlebar", v => ({ titlebar: v })), "Title bar")),
        field("Border", el("span.swas", {}, num(t.border || 0, 0, 8, 1, px, "Border", set("border", v => ({ border: v })), 96), swatch(t.border_color || c.accent, v => { t.border_color = v; if (!t.border) { t.border = 2; fillEdit() } touched({ borderColor: v, border: t.border }) }, "Colour of the border"))),
        t.border_color && el("div.end", {}, btn("Use the accent colour", () => { t.border_color = null; touched({ borderColor: null }, { re: true }) }, { cls: "s plain" })),
        field("Round corners", toggle(t.rounded, v => { t.rounded = v; touched(null, { re: true }) }, "Round corners"), "For all windows"),
        t.rounded && fx && field("How round", num(t.radius ?? 12, 0, 40, 1, px, "How round the corners are", set("radius", v => ({ radius: v })))), t.rounded && !fx && cornerNote(cn)),
      group("When you move a window", field("See-through", num(100 - (t.move_opacity ?? C.now.move), 0, 90, 5, x => x ? x + " %" : "No", "How see-through a window is while you move it", x => { t.move_opacity = 100 - x; touched() })),
        field("Wobbles", toggle(w.on, v => wob({ on: v }, true), "Wobbly windows")),
        w.on && field("How much", select([...C.wobblySets.map(([n], i) => [i, n]), ["own", "Your own"]], w.advanced ? "own" : w.level, k => k === "own" ? wob({ advanced: true }, true) : wob({ advanced: false, level: k, stiffness: C.wobblySets[k][1], drag: C.wobblySets[k][2], move_factor: C.wobblySets[k][3] }, true), { label: "How much windows wobble" })),
        ...(w.on && w.advanced ? [field("Stiffness", num(w.stiffness, 1, 50, 1, x => x, "Stiffness", x => wob({ stiffness: x })), "Low is floppy"), field("Swing", num(w.drag, 50, 99, 1, x => x, "Swing", x => wob({ drag: x })), "High keeps wobbling longer"), field("Pull", num(w.move_factor, 1, 50, 1, x => x, "Pull", x => wob({ move_factor: x })))] : []),
        w.on && field("While moving", toggle(w.move, v => wob({ move: v }), "Wobble while moving")), w.on && field("While resizing", toggle(w.resize, v => wob({ resize: v }), "Wobble while resizing")))]
  },
  prompt(D) {
    const s = D.shell, C = ED.ch; if (s.mode === "raw") return [el("h1", "Prompt"), ownFiles("shell", "zsh config")]
    const cur = PROMPTS[s.prompt] ? s.prompt : "informative"
    return [el("h1", "Prompt"), el("div.prs", { role: "radiogroup", "aria-label": "Prompt" }, Object.entries(PROMPTS).map(([k, [n, sub]]) => el("button.pr", { role: "radio", "aria-checked": cur === k, onclick: () => { s.prompt = k; touched({ prompt: k }, { re: true }); fly() } }, el("span.prp", { style: `background:${TERM[ED.L.term].bg}` }, promptPic(k)), el("b", n), el("small", sub)))),
      group("", field("Your name", toggle(s.show_user !== false, v => { s.show_user = v; touched({ showUser: v }, { re: true }) }, "Your name"), "In the last two"), field("System logo", toggle(s.os_icon !== false, v => { s.os_icon = v; touched({ osIcon: v }, { re: true }) }, "System logo")),
        C.zsh ? field("Use zsh", toggle(s.zsh !== false, v => { s.zsh = v; touched() }, "Use zsh"), "In kitty. Your login shell stays") : field("Use zsh", btn("Copy command", () => { rice.call("copy_text", C.zshHint); toast("Copied. Paste it into a terminal.") }, { cls: "s" }), "Not installed yet"))]
  },
  efetch(D) {
    const f = D.fetch, head = [el("h1", "Fetch"), group("", field("Part of this look", toggle(!!f, v => {
      if (!v) { ED.kept = D.fetch; return editDo("fetch-off", null, { wipe: false }) }
      if (ED.kept) { D.fetch = ED.kept; ED.kept = null; return touched(null, { re: true, play: true }) }
      editDo("fetch-on", null, { wipe: false, play: true })
    }, "Part of this look"), f ? null : "Your fetch stays as it is"), f && field("Same as on the Fetch page", btn("Copy", () => editDo("fetch-on", null, { wipe: false, play: true }), { cls: "s" })))]
    if (!f) return head; if (f.mode === "raw" || !f.logo) return [...head, ownFiles("fetch", "fastfetch config")]
    return [...head, group("Ready-made", el("div.top", {}, seg([["themes", "Themes"], ["logos", "Logos"], ["fonts", "Fonts"]], ED.tab, k => { ED.tab = k; $(".v-edit .fgal").replaceChildren(); editGallery() }, { cls: "fill" })), el("div.fgal.tiles3")), ...fetchControls(f, (re, play) => touched(null, { re, play }), null)]
  },
  panels(D) {
    const e = ED.ed, two = ED.ch.screens.length > 1, on = i => two ? `, screen ${i + 1}` : "", take = text => el("button.ownb", { onclick: async () => { if (await editDo(null, null, { name: "edit_panels" })) toast("Your panels and widgets are in this look now.") } }, ico("save", 20), text)
    const rows = [...e.bars.map(b => el("div", {}, el("small", b.title + on(b.screen)), el("span", b.widgets.join(", ") || "Empty"))), ...e.desks.filter(k => k.widgets.length).map(k => el("div", {}, el("small", "Desktop" + on(k.screen)), el("span", k.widgets.join(", ")))),
      e.icons.length > 0 && el("div", {}, el("small", `${e.icons.length} ${e.icons.length === 1 ? "icon" : "icons"} on the desktop`), el("span", e.icons.slice(0, 6).join(", ") + (e.icons.length > 6 ? ` and ${e.icons.length - 6} more` : "")))]
    if (!e.from) return [el("h1", "Panels"), el("p.about", "This look leaves your panels and widgets alone."), take("Save the ones I have now"), el("p.sub", "Want other ones? Arrange them in Plasma first: right-click the desktop and choose Enter Edit Mode.")]
    return [el("h1", "Panels"), el("p.about", e.from === "theme" ? "They come with the global theme." : e.at ? `Saved ${(d => /^(Today|Yesterday)$/.test(d) ? d.toLowerCase() : "on " + d)(dayName(new Date(e.at.replace(" ", "T"))))} at ${e.at.slice(11, 16)}.` : "Saved with this look."),
      group("", el("div.facts2", {}, rows)), e.from === "saved" && group("", field("Window manager settings", toggle(D.layout.kwin, v => { D.layout.kwin = v; touched() }, "Window manager settings"), "Tiling, effects and virtual desktops")),
      take(e.from === "theme" ? "Save my own panels instead" : "Use the panels I have now"), e.from === "saved" && el("div.end", {}, btn("Leave panels out of this look", () => editDo("panels-drop"), { cls: "s plain" }))]
  },
}
// the kwin effect that rounds the corners is missing, too old or waiting for a new login
function cornerNote(cn) {
  return el("div.own", {}, el("b", cn.state === "relogin" ? "Starts after you log out and back in" : cn.state === "outdated" ? "Has to be built again" : "Needs a window effect"), el("p", cn.problem + "."), cn.cmd && el("code", cn.cmd),
    cn.ostree && el("p", "Reboot after installing it. If an update brings a newer KWin, it has to be installed again. Undo with: rpm-ostree uninstall kwin-effect-roundcorners"),
    el("div.acts", {}, cn.cmd ? [btn(cn.state === "outdated" ? "Build it" : "Install", () => ask("corners_get"), { cls: "s" }), btn("Copy command", () => { rice.call("copy_text", cn.cmd); toast("Copied. Paste it into a terminal.") }, { cls: "s plain" })] : cn.state !== "relogin" && btn("Project page", () => rice.call("open_link", cn.url), { cls: "s" })))
}
async function editGallery() {
  const t = ED.tab, f = ED.data?.fetch; if (!f?.logo) return; const colors = ED.data.terminal.colors, d = await gallery(t, f, colors), box = $(".v-edit .fgal"); if (!box || t !== ED.tab || !ED.data) return
  const names = t === "themes" ? S.fetchLists.themes.map(x => [x.id, x.name]) : S.fetchLists[t], bg = TERM[ED.L.term].bg, cur = ED.ed.marks?.[markOf[t]]; await loadSmall(ED.L.wall); box.className = "fgal " + (t === "themes" ? "tiles2" : "tiles3")
  box.replaceChildren(...names.filter(([k]) => d[k]).map(([k, n]) => {
    let cv; if (t === "themes") { cv = el("canvas"); paintFetch(fit(cv, 152, 86), 152, 86, { ...ED.L, tabs: null }, d[k]) } else cv = logoTile(d[k], bg, 100, 64)
    return tile(cur === k, cv, n, () => editDo(t === "themes" ? "theme-fetch" : markOf[t], k, { wipe: false, play: true }), k)
  }))
}
function fillEdit() {
  const v = $(".v-edit"), s = $(".scroll", v), y = s.dataset.sec === ED.k + ED.sec ? s.scrollTop : 0
  s.replaceChildren(...(ED.data ? INSP[ED.sec](ED.data) : [el("h1", SECT.find(x => x[0] === ED.sec)[1])]).flat().filter(Boolean)); s.dataset.sec = ED.k + ED.sec; s.scrollTop = y; editFoot()
  if (ED.sec === "efetch" && ED.data) { const h = ED.galH; if (h) $(".fgal", s)?.style.setProperty("min-height", h + "px"); s.scrollTop = y; editGallery().then(() => { const g = $(".fgal", s); if (g) { g.style.minHeight = ""; ED.galH = g.offsetHeight; if (s.dataset.sec === ED.k + ED.sec) s.scrollTop = y } }) }
  $(".ehead", v).replaceChildren(nameCanvas(ED.L.name, 520, S.size === "wide" ? 62 : 50))
}
// the ring stays clear of the panel on the right
STAGE.edit = P => { const O = stdOrbit(P), i = $(".v-edit .insp"); if (S.size === "wide" && i) O.orbit.rx = Math.min(O.orbit.rx, boxOf(i).left - boxOf(app).left - O.orbit.cx - 6); return O }
