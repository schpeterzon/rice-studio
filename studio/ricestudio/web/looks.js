// ---------------------------------------------------------------- the Looks page: picking, applying, saving, and looks from outside
VIEW.looks = v => {
  v.classList.add("v-shelf")
  v.append(el("div.hero", {}, el("div.info"), el("div.picw", {}, el("div.pic", { "data-pic": true }))),
    el("div.shelf", {}, el("div.shead", {}, el("h2", "Your looks"),
      btn("Save this desktop", () => saveDialog(), { cls: "s plain", ic: "save", title: "Save this desktop" }), btn("New look", () => newDialog(), { cls: "s plain", ic: "plus", title: "New look" })),
      el("div.row", { role: "listbox" })))
  fillShelf(); fillInfo()
}
ENTER.looks = instant => { if (S.sel) showLook(S.sel, null, instant) }
RESIZE.looks = () => fillInfo()
CARDS.looks = () => fillShelf()

// ---- what webdata.home() says becomes the state of the page
function takeHome(h, sel) {
  for (const raw of h.looks) takeLook(raw)
  for (const k in LOOKS) if (k !== OUT && !h.looks.some(l => l.id === k)) delete LOOKS[k]
  order = h.looks.map(l => l.id); S.since = h.since; S.outside = h.outside
  S.used = LOOKS[h.used] ? h.used : null
  if (h.outside) {
    S.before = LOOKS[h.outside.before] ? h.outside.before : null; S.used = OUT
    LOOKS[OUT] ||= { ...(LOOKS[S.before] || LOOKS[order[0]]), key: OUT, name: h.outside.name, about: "" }   // until its own picture is there
    order.unshift(OUT)
  } else delete LOOKS[OUT]
  if (sel && LOOKS[sel]) S.sel = sel
  if (!LOOKS[S.sel]) S.sel = S.used || order[0]
}
async function newHome(h, sel) {
  if (!h) return
  takeHome(h, sel); refresh(); if (S.view === "looks" && S.sel) showLook(S.sel)
  await loadCards()
  if (S.outside) outsidePicture()
}
// the small pictures; every card is drawn as soon as its own is there
const loadCards = () => Promise.all(order.map(async k => { const t = LOOKS[k].wall; if (t && !IMG["s:" + t]) { await loadSmall(t); drawCard(k) } }))
async function outsidePicture() {
  const raw = await rice.call("outside_look").catch(() => null); if (!raw || !S.outside) return
  takeLook({ ...raw, about: "" }, OUT).name = S.outside.name
  await loadSmall(LOOKS[OUT].wall); refresh(); if (S.view === "looks" && S.sel === OUT) showLook(OUT)
}

// ---- the row of cards
const CARD = 208
function drawCard(k) {
  const cv = $(`.v-looks .card[data-k="${CSS.escape(k)}"] canvas`), L = LOOKS[k]; if (!cv || !L) return
  paintDesktop(fit(cv, CARD, 117), CARD, 117, L)
}
function fillShelf() {
  const row = $(".v-looks .row"), left = row.scrollLeft
  row.replaceChildren(...order.map(k => {
    const L = LOOKS[k], used = S.used === k
    return el("button.card" + (k === OUT ? ".out" : ""), { role: "option", "aria-selected": S.sel === k, "data-k": k, onclick: e => { const r = boxOf(e.currentTarget); pick(k, [r.left + r.width / 2, r.top]) }, ondblclick: () => { if (k !== OUT) edit(k) } },
      el("span.th", {}, el("canvas")), el("span.cap", {}, planet(L.world, 10, { moon: used ? 42 : null }), el("span", {}, el("b", L.name), el("small", k === OUT ? "Not saved yet" : used ? "In use" : L.wallName))))
  }))
  order.forEach(drawCard); row.scrollLeft = left
  // a newly picked look, and the one in use when the window opens, may sit outside the row
  if (fillShelf.sel !== S.sel) { fillShelf.sel = S.sel; requestAnimationFrame(() => $("[aria-selected=true]", row)?.scrollIntoView({ block: "nearest", inline: "nearest" })) }
}

// ---- the words and buttons on the left
function fillInfo() {
  const k = S.sel, L = LOOKS[k], box = $(".v-looks .info"); if (!L) return
  const used = S.used === k, out = k === OUT, wide = S.size === "wide", busy = S.busy === k, fact = (i, s) => el("div", {}, ico(i, 18), el("span", s))
  const buttons = busy ? null : out ? [btn("Save as a look", () => saveDialog(), { cls: "hot" }), S.outside?.back && btn("Go back", () => goBack()), btn("", e => outsideMenu(e.currentTarget), { cls: "round", ic: "more", title: "More" })]
    : [used ? btn("Customize", () => edit(k), { cls: "hot" }) : btn("Apply", () => apply(k), { cls: "hot" }), used ? btn("Apply again", () => apply(k)) : btn("Customize", () => edit(k)), btn("", e => lookMenu(e.currentTarget), { cls: "round", ic: "more", title: "More" })]
  const about = out ? (S.outside?.since ? `Another program changed your desktop on ${S.outside.since}.` : "Another program changed your desktop.") : L.about
  box.replaceChildren(...[el("div.words", {}, nameCanvas(L.name, wide ? 350 : 300, wide ? 112 : 84), about ? el("p.about", about) : ""),
    el("div.facts", {}, fact("wallpaper", L.wallName), fact("look", L.scheme), fact("terminal", L.raw ? "Your own kitty config" : `${L.termName || TERM[L.term].name}, ${L.font}`)), paletteDots(L),
    busy ? el("div.prog", { role: "status" }, el("b", S.step?.[0] || "Saving a restore point"), el("small", S.step?.[1] || "This takes a few seconds")) : el("div.acts", {}, buttons),
    busy ? null : out ? S.before && el("p.sub", `Going back restores ${LOOKS[S.before].name} and its settings.`) : used ? el("p.sub", S.since ? `In use since ${S.since}` : "In use")
      : el("button.link.sub", { onclick: e => partsMenu(e.currentTarget) }, el("span", partsText()), ico("down", 16))].filter(Boolean))
}
const partsOf = () => S.allParts.map(p => p[0]).filter(k => S.parts[k] !== false)
const partsText = () => { const n = partsOf().length, all = S.allParts.length; return n < all ? `Applies ${n} of ${all} parts` : "Applies everything" }
function refresh() { fillShelf(); fillInfo(); if (S.view !== "edit") drawRail(); if (S.view === "looks") { Stage.moon = S.used === S.sel ? 42 : null; Stage.unsaved = S.sel === OUT; Stage.dirty = true } }
function pick(k, at) {
  if (!LOOKS[k]) return
  S.sel = k; S.parts = {}; $$(".v-looks .card").forEach(c => c.setAttribute("aria-selected", c.dataset.k === k)); fillInfo()
  if (S.view !== "looks") return
  showLook(k, at)
  const card = $(".v-looks .card[aria-selected=true]"); if (!card) return
  const row = card.parentElement, b = boxOf(card), r = boxOf(row)
  if (b.left < r.left + 4 || b.right > r.right - 4) glide(row, row.scrollLeft + b.left - r.left - 5)
}
function showLook(k, at, instant) {
  const L = LOOKS[k]; if (!L) return
  setRatio(L.ratio)
  Stage.show((c, w, h) => paintDesktop(c, w, h, LOOKS[k] || L), { tint: tintOf(L), ring: WORLDS[L.world].ring, at, instant })
  Stage.moon = S.used === k ? 42 : null; Stage.unsaved = k === OUT
  loadBig(L.wall).then(fresh => { if (fresh && S.sel === k && S.view === "looks") { Stage.tint = tintOf(L); Stage.render() } })
}
function setRatio(r) { const v = String(clamp(r || 16 / 9, 1, 3.6).toFixed(4)); if (app.style.getPropertyValue("--ratio") !== v) { app.style.setProperty("--ratio", v); aim() } }

// ---- applying
async function apply(k) {
  if (S.busy) return toast("Wait until this look is applied.")
  const info = await ask("before_apply", k); if (!info) return
  if (info.programs.length && !await yesNo("Install programs too?", [`${LOOKS[k].name} also installs programs that are saved in it:`, info.programs.join(", "), "Only apply it if you trust where it comes from."], "Apply")) return
  const parts = partsOf().filter(id => !info.parts.find(p => p.id === id)?.off)
  run(k, () => rice.call("apply", k, parts), () => `${LOOKS[k].name} is on.`)
}
const goBack = () => run(S.before || S.sel, () => rice.call("outside_back"), () => S.used && LOOKS[S.used] ? `${LOOKS[S.used].name} is back.` : "Your desktop is back.")
const undo = () => run(S.sel, () => rice.call("undo"), () => "Your desktop is back to how it was.", false)
// the moon goes round the picture once while Rice Studio works
async function run(k, work, words, canUndo = true) {
  if (S.busy) return
  if (S.view !== "looks") go("looks"); if (S.sel !== k) pick(k)
  S.busy = k; S.step = null; Stage.p0 = 42; Stage.moon = 42; Stage.progress = 0; Stage.unsaved = false; fillInfo()
  let goal = .06
  const move = () => { Stage.progress += (Math.max(goal, Stage.progress) - Stage.progress) * .07; goal = Math.min(goal + .0002, .97); Stage.moon = 42 + 360 * Stage.progress; return true }
  const step = ([part, i, n]) => { goal = .1 + .88 * (i + .5) / n; S.step = [i >= n - 1 ? "Finishing" : S.allParts.find(p => p[0] === part)[1], `Step ${i + 1} of ${n}`]; const p = $(".prog"); if (p) { p.firstChild.textContent = S.step[0]; p.lastChild.textContent = S.step[1] } }
  Stage.hooks.push(move); applying = step
  let res = null, failed = null
  try { res = await work() } catch (e) { failed = e.message }
  Stage.hooks.splice(Stage.hooks.indexOf(move), 1); applying = null; Stage.progress = null; Stage.moon = null; S.busy = null
  if (!res) { fillInfo(); refresh(); return toast("Failed: " + failed) }
  await newHome(res.home, res.home.used)
  if (res.errors.length) return problems(res.errors)
  toast(words(), canUndo && "Undo", undo); if (res.corners) corners(res.corners)
}
let applying = null
rice.on("step", v => applying?.(v))
const problems = errors => toast(errors.length === 1 ? "One part had a problem." : `${errors.length} parts had problems.`, "Details", () => dialog(shut => [el("h2", "Applied with problems"), ...errors.map(e => el("p", e)), el("div.acts", {}, btn("Copy", () => { rice.call("copy_text", errors.join("\n")); toast("Copied.") }), btn("Close", shut, { cls: "hot" }))]))
// rounded corners need their KWin effect: say so when it doesn't run
function corners(c) {
  if (!c?.on || !c.problem) return
  if (c.state === "relogin") toast("Rounded corners start after you log out and back in.")
  else toast(c.state === "outdated" ? "Rounded corners are off since a KWin update." : "Rounded corners need an extra window effect.", c.state === "outdated" ? "Rebuild" : "Install", () => ask("corners_get"))
}

// ---- menus and dialogs
function partsMenu(a) {
  const k = S.sel, box = el("div", {}, el("h4", "What to apply")), say = $(".v-looks .link span")
  popover(a, () => { ask("before_apply", k).then(info => { if (!info) return
    box.append(...info.parts.map(p => { const t = toggle(!p.off && S.parts[p.id] !== false, v => { S.parts[p.id] = v; say.textContent = partsText() }, p.title); t.disabled = p.off; return field(p.title, t, p.sub) })); placePop() }); return box }, { w: 380 })
}
function lookMenu(a) {
  const k = S.sel, L = LOOKS[k]
  popover(a, () => el("div", {}, item("copy", "Duplicate", async () => { const r = await ask("duplicate", k); if (r) newHome(r.home, r.id) }), item("edit", "Rename…", () => nameDialog("Rename this look", L.name, "Rename", async v => newHome(await ask("rename", k, v), k))),
    item("folder", "Open its folder", () => ask("open_folder", k)), el("hr"), item("trash", "Delete…", () => askDelete(k), { bad: 1 })))
}
async function askDelete(k) {
  if (!await yesNo(`Delete ${LOOKS[k].name}?`, ["The look and its saved panels and settings are removed. Your desktop doesn't change."], "Delete", { bad: true, no: "Keep it" })) return
  const i = order.indexOf(k), next = order[i + 1] || order[i - 1], name = LOOKS[k].name, h = await ask("delete", k)
  if (h) { await newHome(h, next); toast(`${name} is deleted.`) }
}
const yesNo = (title, lines, yes, { bad, no = "Cancel" } = {}) => new Promise(done => {
  let said = false; dialog(shut => [el("h2", title), ...lines.map(l => el("p", l)), el("div.acts", {}, btn(no, shut), btn(yes, () => { said = true; shut() }, { cls: bad ? "danger" : "hot" }))], { closed: () => done(said) })
})
function nameDialog(title, value, ok, done, more = []) {
  dialog(shut => {
    const inp = el("input.inp", { value: value || "", placeholder: "Name", "aria-label": "Name", maxlength: 40 }), send = () => { const v = inp.value.trim(); if (!v) return inp.focus(); shut(); done(v) }
    inp.addEventListener("keydown", e => e.key === "Enter" && send()); return [more[0], el("h2", title), more[1], inp, el("div.acts", {}, btn("Cancel", shut), btn(ok, send, { cls: "hot" }))]
  })
}
// a small picture of the desktop in a dotted frame: not saved yet
function dotted(L, w) {
  const cv = el("canvas.dotpic"), h = w / clamp(L.ratio, 1.3, 2.6), c = fit(cv, w, h), b = canvas((w - 20) * 2, (h - 20) * 2); paintDesktop(b.getContext("2d"), b.width, b.height, L)
  c.save(); rr(c, 10, 10, w - 20, h - 20, 11); c.clip(); c.drawImage(b, 10, 10, w - 20, h - 20); c.restore(); c.setLineDash([.1, 8]); c.lineCap = "round"; c.lineWidth = 3; c.strokeStyle = "#f4f6fb"; rr(c, 3, 3, w - 6, h - 6, 17); c.stroke(); return cv
}
function saveDialog() {
  const L = LOOKS[S.used]
  nameDialog("Save this desktop", S.used === OUT ? L.name : "", "Save", async v => {
    const wait = toast("Saving your desktop…", null, null, true), r = await ask("save_desktop", v); wait(); if (!r) return
    if (S.view !== "looks") go("looks"); await newHome(r.home, r.id); $(".v-looks .row").scrollLeft = 0; toast(`${v} is saved.`)
  }, [L && dotted(L, 384), el("p", "Saves your wallpapers, colours, icons, fonts, sounds, panels, widgets, desktop icons, fetch, kitty and shell files exactly as they are now.")])
}
const newDialog = () => nameDialog("New look", "", "Start", async v => { const r = await ask("new_look", v); if (r) { await newHome(r.home, r.id); edit(r.id) } }, [null, el("p", "It starts simple, and your desktop stays as it is until you apply it.")])
function openMenu(a) {
  popover(a, () => el("div", {}, item("down", "Look for updates", () => checkUpdate(true), { sub: S.version ? `You have version ${S.version}` : null }),
    field("Look for updates by itself", toggle(S.autoCheck, v => { S.autoCheck = v; rice.call("update_auto", v) }, "Look for updates by itself")), el("hr"),
    field("Notice changes from outside", toggle(S.watch, async v => { S.watch = v; await ask("watch_set", v) }, "Notice changes from outside"), "When another program restyles your desktop"),
    el("hr"), item("folder", "Project page", () => rice.call("open_link", "https://github.com/schpeterzon/rice-studio"))), { w: 340, right: true })
}

// ---- another program changed the desktop: it is shown as a look that isn't saved yet
function outsideMenu(a) {
  popover(a, () => el("div", {}, item("check", "Keep it and don't ask again", async () => { const h = await ask("outside_keep"); if (h) { await newHome(h, OUT); toast("Rice Studio won't ask about this one again.") } }),
    item("schedule", "Remind me later", () => { S.later = true; pick(S.before || order[1]); drawRail(); toast("Your desktop stays as it is. The first card shows it.") })))
}
let lookAgain
async function checkLook() {
  if (S.busy || S.view === "edit") return
  const h = await rice.call("check_look").catch(() => null); if (!h || S.busy) return
  const was = S.outside?.name + S.outside?.since, now = h.outside?.name + h.outside?.since
  if (was !== now || h.used !== S.usedId) { S.usedId = h.used; await newHome(h, h.outside && was !== now && S.view === "looks" ? OUT : null) }
  clearTimeout(lookAgain); if (!h.still) lookAgain = setTimeout(checkLook, 40000)
}
rice.on("focus", () => checkLook())

// ---- updates
async function checkUpdate(loud) {
  const u = await (loud ? ask("update_check") : rice.call("update_check").catch(() => null)); if (!u && !loud) return
  S.update = u?.available ? u : null; drawRail()
  if (loud && u) u.available ? updateDialog() : toast(`Rice Studio is up to date${u.current ? ` (${u.current})` : ""}.`)
}
function updateDialog() {
  const u = S.update; if (!u) return
  dialog(shut => [el("h2", "An update is ready"), ...(u.changes || []).slice(0, 6).map(c => el("p", c)), el("div.acts", {}, btn("Later", shut), btn("Install it", async () => {
    shut(); const wait = toast("Installing the update…", null, null, true), r = await ask("update_apply"); wait(); if (!r) return
    S.update = null; drawRail(); toast(r.plasma ? "Installed. The live wallpaper needs you to log out and in again." : "The update is installed.", "Restart Rice Studio", () => rice.call("restart"))
  }, { cls: "hot" }))])
}
