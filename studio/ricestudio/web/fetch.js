// ---------------------------------------------------------------- fetch: what a new terminal greets you with
// s: the settings as they are on the page. Every change goes to Rice Studio, which draws the preview from them.
const FT = { s: null, saved: "", look: null, marks: {}, preview: null, applied: false, original: false, start: "anim", tab: "themes", rev: 1, ask: 0 }
const fetchLook = () => LOOKS[FT.look] || LOOKS[S.used] || LOOKS[S.sel] || Object.values(LOOKS)[0]
const SRC = [["shape", "A shape"], ["text", "Text"], ["image", "Picture or GIF"], ["distro", "Your system's logo"], ["none", "Nothing"]]
const LAYS = [["box", "Box"], ["tree", "Tree"], ["panel", "Leaders"], ["lines", "Lines"], ["minimal", "Icons"]]
const OPENS = [["anim", "Animated logo"], ["still", "Still logo"], ["off", "Nothing"]]
const plain = t => t.replace(/ \(.*\)$/, "")          // "Decode (scrambled → sharp)" is "Decode" here
const fileName = p => (p || "").split("/").pop()
const fetchDirty = () => FT.s && JSON.stringify(FT.s) !== FT.saved

VIEW.fetch = v => {
  v.classList.add("v-insp")
  v.append(el("div.left", {}, el("div.picw", {}, el("div.pic", { "data-pic": true, title: "Play it again", onclick: () => replay() })),
    el("div.shelf", {}, el("div.shead", {}, seg([["themes", "Themes"], ["logos", "Logos"], ["fonts", "Fonts"]], "themes", k => { FT.tab = k; fillGallery(true) }), el("span.gap"), btn("Replay", () => replay(), { cls: "s plain", ic: "replay", title: "Replay" })),
      el("div.row.tiles", { role: "listbox", "aria-label": "Ready-made" }))),
    el("div.insp", {}, el("div.scroll"), el("div.foot", {}, btn("Open in a terminal", () => ask("fetch_terminal", FT.s), { cls: "plain" }), btn("Apply", () => applyFetch(), { cls: "hot" }))))
}
ENTER.fetch = async instant => {
  Stage.moon = 42; if (FT.s) { fillFetch(); fillGallery(true) } showFetch(instant)
  if (fetchDirty()) return
  const d = await ask("fetch"); if (!d || fetchDirty()) return
  const first = !FT.s; takeFetch(d); FT.saved = JSON.stringify(d.s)
  if (S.view === "fetch") { fillFetch(); fillGallery(first); showFetch(true); if (first && !instant) replay() }
}
LEAVE.fetch = () => { FT.run = null; FT.rev = 1 }
RESIZE.fetch = () => { if (FT.s) fillGallery() }
function takeFetch(d) { Object.assign(FT, d) }

// ---- the picture
const paintPreview = (c, w, h) => { const L = fetchLook(); return paintFetch(c, w, h, { ...L, tabs: null }, FT.preview, FT.rev) }
function showFetch(instant) {
  const L = fetchLook(); if (!L) return
  setRatio(L.ratio); Stage.show(paintPreview, { tint: tintOf(L), ring: WORLDS[L.world].ring, instant }); Stage.unsaved = !!fetchDirty()
  loadBig(L.wall).then(fresh => { if (fresh && S.view === "fetch") { Stage.tint = tintOf(L); Stage.render() } })
}
// plays the logo's effect once
function replay(secs = FT.s?.logo.seconds, effect = FT.preview?.effect) {
  if (REDUCED || !secs || (effect || "none") === "none") { FT.rev = 1; return Stage.render() }
  const t0 = performance.now(), run = FT.run = {}, hook = now => {
    const off = () => Stage.hooks.splice(Stage.hooks.indexOf(hook), 1); if (FT.run !== run) { off(); return false }
    FT.rev = clamp((now - t0) / (secs * 1000)); Stage.render(); if (FT.rev >= 1) off(); return true
  }
  Stage.hooks.push(hook)
}

// ---- changes
function fetchChanged(re, play) {
  Stage.unsaved = !!fetchDirty(); Stage.dirty = true; fetchFoot(); if (re) fillFetch()
  clearTimeout(FT.timer); FT.timer = setTimeout(() => fetchAsk(play), 90)
}
async function fetchAsk(play, kind = null, key = null) {
  clearTimeout(FT.timer); const n = ++FT.ask, d = await ask("fetch_change", FT.s, kind, key); if (!d || n !== FT.ask) return
  // the settings on the page stay the ones the user is working on, unless something ready-made was chosen
  if (kind) FT.s = d.s; FT.marks = d.marks; FT.preview = d.preview; if (S.view !== "fetch") return
  Stage.unsaved = !!fetchDirty(); fetchFoot(); if (kind) fillFetch(); markGallery(); play || kind ? replay() : Stage.render()
  if (FT.tab === "fonts" && !kind) { clearTimeout(FT.fontsT); FT.fontsT = setTimeout(() => S.view === "fetch" && FT.tab === "fonts" && fillGallery(), 500) }
}
async function applyFetch() {
  if (!FT.s || FT.busy) return; FT.busy = true; fetchFoot(); clearTimeout(FT.timer); FT.ask++
  const was = FT.applied ? JSON.parse(FT.saved) : null, d = await ask("fetch_apply", FT.s); FT.busy = false
  if (d) { takeFetch(d); FT.saved = JSON.stringify(d.s); Stage.unsaved = false; Stage.dirty = true; if (S.view === "fetch") { fillFetch(); Stage.render() }
    toast(FT.start === "off" ? "Saved. Type rice-fetch to see it." : "New terminals greet you with this now.", "Undo", async () => { const b = was ? await ask("fetch_apply", was) : await ask("fetch_original"); if (b) fetchBack(b) }) }
  fetchFoot()
}
function fetchBack(d) { FT.ask++; takeFetch(d); FT.saved = JSON.stringify(d.s); if (S.view !== "fetch") return; Stage.unsaved = false; fillFetch(); markGallery(); Stage.render(); fetchFoot(); replay() }
async function fetchOriginal() {
  if (!await yesNo("Go back to your own fetch?", ["Your fastfetch setup from before Rice Studio comes back. What you made here stays saved."], "Go back")) return
  const d = await ask("fetch_original"); if (d) { fetchBack(d); toast("Your own fetch is back.") }
}
function fetchFoot() {
  const f = $(".v-fetch .foot"); if (!f || !FT.s) return; const b = $(".hot", f)
  b.disabled = !!FT.busy || (FT.applied && !fetchDirty()); b.textContent = FT.busy ? "Applying…" : FT.applied && !fetchDirty() ? "In use" : "Apply"
}

// ---- the shelf: themes, logos and fonts
function logoTile(P, bg, w = 148, h = 92) {
  const cv = el("canvas"), c = fit(cv, w, h); c.fillStyle = bg; c.fillRect(0, 0, w, h); if (!P?.w) return cv
  const s = Math.min((w - 28) / P.w, (h - 24) / P.h), x = (w - P.w * s) / 2, y = (h - P.h * s) / 2
  if (P.text) { const fs = s * 1.6; letters(c, P, x, y, s, s * 2, fs, 1) } else pixels(c, P, x, y, s)
  return cv
}
const GAL = {}     // what the shelf shows, until something it is drawn from changes
async function gallery(kind, s, colors) {
  const L = s.logo, key = kind === "fonts" ? JSON.stringify([L.text, L.colors, L.gradient, L.style]) : kind === "shapes" ? JSON.stringify(L.colors) : kind + (colors?.name || FT.look)
  if (GAL[kind]?.key !== key) { const d = await ask("fetch_gallery", kind, s, colors || null); if (d) GAL[kind] = { key, d } }
  return GAL[kind]?.d || {}
}
const markOf = { themes: "theme", logos: "logo", fonts: "font" }
async function fillGallery(top) {
  const row = $(".v-fetch .row"), t = FT.tab, L = fetchLook(), n = FT.gal = (FT.gal || 0) + 1; if (!FT.s || !L) return
  const names = t === "themes" ? S.fetchLists.themes.map(x => [x.id, x.name]) : S.fetchLists[t], bg = TERM[L.term].bg
  if (top && !GAL[t]) row.replaceChildren(...names.map(([, name]) => el("button.card" + (t === "themes" ? ".wide" : ""), { disabled: true }, el("span.th"), el("span.cap", {}, el("span", {}, el("b", name))))))
  const d = await gallery(t, FT.s); if (n !== FT.gal) return
  await loadSmall(L.wall); const x = row.scrollLeft
  row.replaceChildren(...names.filter(([k]) => d[k]).map(([k, name]) => {
    let cv; if (t === "themes") { cv = el("canvas"); paintFetch(fit(cv, 208, 117), 208, 117, { ...L, tabs: null }, d[k]) } else cv = logoTile(d[k], bg)
    return el("button.card" + (t === "themes" ? ".wide" : ""), { role: "option", "aria-selected": FT.marks[markOf[t]] === k, "data-k": k, onclick: () => { FT.marks = { ...FT.marks, [markOf[t]]: k }; markGallery(); fetchAsk(true, markOf[t], k) } }, el("span.th", {}, cv), el("span.cap", {}, el("span", {}, el("b", name))))
  }))
  row.scrollLeft = top ? 0 : x; if (top) $("[aria-selected=true]", row)?.scrollIntoView({ block: "nearest", inline: "center" })
}
CARDS.fetch = () => fillGallery()
const markGallery = () => $$(".v-fetch .row .card").forEach(c => c.setAttribute("aria-selected", c.dataset.k === FT.marks[markOf[FT.tab]]))

// ---- the settings; Customize shows the same ones for a look's own fetch
// the five layouts as small drawings instead of words
function layoutTile(style) {
  const cv = el("canvas"), c = fit(cv, 52, 38), a = "#dfe6ff", d = "#5b689b"
  for (let i = 0; i < 4; i++) {
    const y = 8 + i * 7.4, x = style === "box" ? 10 : style === "panel" ? 6 : 14; c.fillStyle = a; c.beginPath(); c.arc(x, y, 1.7, 0, TAU); c.fill()
    if (style === "panel") { c.fillRect(x + 4, y - 1, 9, 2); c.fillStyle = d; for (let k = 0; k < 4; k++) c.fillRect(x + 16 + k * 4, y - .5, 1.6, 1.4); c.fillStyle = a; c.fillRect(x + 33, y - 1, 8, 2) }
    else { if (style !== "minimal") c.fillRect(x + 5, y - 1, 8, 2); c.fillStyle = d; c.fillRect(x + (style === "minimal" ? 6 : 16), y - 1, 14 - i % 2 * 4, 2) }
    if (style === "tree") { c.fillStyle = d; c.fillRect(6, y - .5, 5, 1.2) }
    if (style === "lines") { c.fillStyle = d; c.fillRect(7, y - 3.7, 1.5, 7.4) }
  }
  c.strokeStyle = d; c.lineWidth = 1.2
  if (style === "box") { rr(c, 3, 2.5, 46, 33, 4); c.stroke() }
  if (style === "tree") { c.beginPath(); c.moveTo(6, 3); c.lineTo(6, 30.5); c.stroke() }
  return cv
}
// change(re, play): re = the controls themselves change too; opening: more controls for the group about new terminals
function fetchControls(s, change, opening) {
  const L = s.logo, I = s.info, F = S.fetchLists, up = (o, k, re, play) => v => { o[k] = v; change(re, play) }
  const pic = L.source === "image", text = L.source === "text", shape = L.source === "shape", ready = F.fonts.find(f => f[0] === fileName(L.font))
  const effects = F.effects.filter(([k]) => k !== "gif" || pic).map(([k, n]) => [k, plain(n)])
  const word = () => { const i = el("input.inp.s", { value: L.text || "", placeholder: "Your word", "aria-label": "Text", maxlength: 60 }); i.addEventListener("input", () => { L.text = i.value; change() }); return i }
  const fonts = [...F.fonts, ...(ready ? [] : [[fileName(L.font), plain(fileName(L.font)).replace(/^sans:bold$/, "Bold")]]), ["+name", "Another font by name…"], ["+file", "Another font file…"]]
  const fontSel = select(fonts, fileName(L.font), async k => {
    if (k === "+name") nameDialog("Which font?", ready ? "" : L.font.includes("/") ? "" : L.font, "Use it", v => { L.font = v; change(true) }, [null, el("p", "Any font that is installed, for example Fira Code:bold.")])
    else if (k === "+file") { const f = await ask("pick_file", "font"); if (f) L.font = f.path }
    else L.font = k === fileName(L.font) ? L.font : F.fontDir + "/" + k
    change(true)
  }, { label: "Font", w: 250 })
  const num = (o, k, a, b, st, fmt, label, play) => slider(o[k], a, b, st, v => { o[k] = v; change(false, play) }, { fmt, w: 120, label })
  const drawn = pic || text || shape, coloured = L.source !== "none" && L.gradient !== "original"
  return [
    group("Logo", field("Shows", select(SRC, L.source, k => {
      if (k === "image" && !L.image) return pickLogo(L, change)
      if (k !== "image" && L.effect === "gif") L.effect = "decode"
      if ((k === "text" || k === "shape") && L.gradient === "original") L.gradient = "diagonal"
      L.source = k; change(true, true)
    }, { label: "Logo" })),
      shape && field("Shape", select(F.shapes.map(([k, n]) => [k, plain(n)]), L.shape, up(L, "shape", false, true), { pic: k => logoTile(GAL.shapes?.d[k], "rgba(0,0,0,0)", 40, 28), label: "Shape" })),
      text && field("Text", word(), "\\n starts a new line"), text && field("Font", fontSel),
      pic && field("Picture", btn("Choose…", () => pickLogo(L, change), { cls: "s" }), fileName(L.image)),
      L.source !== "none" && field("Height", num(L, "rows", 3, 30, 1, x => x + " lines", "Height in lines")),
      L.source !== "none" && field("Colours", el("span.swas", {}, coloured && swatch(L.colors[0], c => { L.colors = [c, L.colors[1]]; change() }, "First colour"), coloured && swatch(L.colors[1], c => { L.colors = [L.colors[0], c]; change() }, "Second colour"),
        select(F.gradients.filter(([k]) => k !== "original" || pic || L.source === "distro").map(([k, n]) => [k, k === "original" ? "Its own" : n]), L.gradient, up(L, "gradient", true), { label: "Which way the colours run" }))),
      drawn && field("Drawn with", seg([["blocks", "Blocks"], ["braille", "Dots"], ["ascii", "Letters"]], L.style, up(L, "style")))),
    group("Opening", opening, field("Effect", select(effects, L.effect || "none", up(L, "effect", true, true), { label: "Effect" })),
      L.effect !== "none" && L.effect !== "gif" && field("Length", num(L, "seconds", .4, 8, .2, x => x.toFixed(1) + " s", "Length of the effect", true)),
      L.source !== "none" && field("Space above", slider(L.padding[0], 0, 10, 1, v => { L.padding[0] = v; change() }, { fmt: x => x === 1 ? "1 line" : x + " lines", w: 120, label: "Space above the logo" })),
      L.source !== "none" && field("Space on the left", slider(L.padding[1], 0, 20, 1, v => { L.padding[1] = v; change() }, { w: 120, label: "Space left of the logo" })),
      L.source !== "none" && field("Space to the text", slider(L.padding[2], 0, 20, 1, v => { L.padding[2] = v; change() }, { w: 120, label: "Space between the logo and the text" }))),
    group("Info lines", el("div.lays", { role: "radiogroup", "aria-label": "Style" }, LAYS.map(([k, n]) => el("button", { role: "radio", "aria-checked": I.style === k, onclick: () => { I.style = k; change(true) } }, layoutTile(k), n))),
      (I.style === "tree" || I.style === "panel" || I.style === "box") && field("Title", (() => { const i = el("input.inp.s", { value: I.title || "", placeholder: "None", "aria-label": "Title", maxlength: 40 }); i.addEventListener("input", () => { I.title = i.value; change() }); return i })()),
      field("Icon colours", seg([["cycle", "One per line"], ["accent", "One for all"]], I.color_mode, up(I, "color_mode", true))),
      I.color_mode === "accent" ? field("Colour", swatch(I.accent, up(I, "accent"), "Colour of the icons"))
        : el("div.accs.few", {}, I.palette.map((c, i) => swatch(c, v => { I.palette[i] = v; change() }, `Colour ${i + 1}`))),
      field("Labels and frame", swatch(I.frame, up(I, "frame"), "Colour of the labels and the frame"))),
    group("What it tells you", pills(s, change), el("p.sub", "Drag to change the order."), el("button.ownb", { onclick: () => linesDialog(s, change) }, ico("edit", 18), "Names, icons and order")),
  ]
}
async function pickLogo(L, change) {
  const f = await ask("pick_file", "logo"); if (!f) return change(true)
  Object.assign(L, { source: "image", image: f.path, gradient: "original", effect: /\.gif$/i.test(f.name) ? "gif" : L.effect === "gif" ? "decode" : L.effect }); change(true, true)
}
function pills(s, change) {
  const on = s.modules.filter(m => m.on), move = (from, to) => { const a = s.modules, i = a.findIndex(m => m.id === from), [m] = a.splice(i, 1); a.splice(a.findIndex(q => q.id === to) + (i <= a.findIndex(q => q.id === to) ? 1 : 0), 0, m) }
  return el("div.pills", {}, [...on, ...s.modules.filter(m => !m.on)].map(m => el("button.pill", {
    "aria-pressed": !!m.on, draggable: "true", onclick: () => { m.on = !m.on; change(true) },
    ondragstart: e => e.dataTransfer.setData("text", m.id), ondragover: e => e.preventDefault(),
    ondrop: e => { e.preventDefault(); const id = e.dataTransfer.getData("text"); if (id === m.id || !s.modules.some(q => q.id === id)) return; move(id, m.id); change(true) },
  }, el("i", m.icon || S.fetchLists.icons[m.id] || " "), m.label || m.id)))
}
// every line with its icon, its name and its place
function linesDialog(s, change) {
  dialog(shut => {
    const list = el("div.lines")
    const fill = focus => {
      const y = list.scrollTop
      list.replaceChildren(...s.modules.map((m, i) => {
        const inp = (k, cls, label, max) => { const n = el("input.inp.s" + cls, { value: m[k], "aria-label": label, maxlength: max }); n.addEventListener("input", () => { m[k] = n.value; change() }); return n }
        const step = d => { const a = s.modules; [a[i], a[i + d]] = [a[i + d], a[i]]; change(); fill([i + d, d]) }
        const up = btn("", () => step(-1), { ic: "up", cls: "s round plain", title: "Move up" }), down = btn("", () => step(1), { ic: "down", cls: "s round plain", title: "Move down" }); up.disabled = !i; down.disabled = i === s.modules.length - 1
        return el("div.line", {}, inp("icon", ".glyph", `Icon of ${m.id}`, 4), inp("label", "", `Name of ${m.id}`, 24), up, down, toggle(m.on, v => { m.on = v; change() }, m.label || m.id))
      })); list.scrollTop = y
      if (focus) { const l = list.children[focus[0]], b = $$(".btn", l); (b[focus[1] < 0 ? 0 : 1].disabled ? b[focus[1] < 0 ? 1 : 0] : b[focus[1] < 0 ? 0 : 1]).focus({ preventScroll: true }); l.scrollIntoView({ block: "nearest" }) }
    }
    fill(); return [el("h2", "Names, icons and order"), el("p", "Icons are Nerd Font characters. Paste any you like."), list, el("div.acts", {}, btn("Done", shut, { cls: "hot" }))]
  }, { w: 480, closed: () => change(true) })
}
function fillFetch() {
  const box = $(".v-fetch .scroll"), y = box.scrollTop, s = FT.s; if (!s) return
  if (s.logo.source === "shape" && !GAL.shapes) gallery("shapes", s)
  const start = field("When a terminal opens", select(OPENS, FT.start, async k => { const m = await ask("fetch_start", k); if (m) { FT.start = m; toast(m === "off" ? "New terminals open without a greeting." : m === "anim" ? "New terminals open with the animated logo." : "New terminals open with the still logo.") } }, { label: "When a terminal opens" }), "Changes right away")
  box.replaceChildren(el("h1", "Fetch"), el("p.about", "What a new terminal greets you with."),
    ...fetchControls(s, fetchChanged, start), ...(FT.original ? [group("", el("button.ownb", { onclick: fetchOriginal }, ico("restore", 18), "Back to your own fetch"))] : []))
  box.scrollTop = y; fetchFoot()
}
