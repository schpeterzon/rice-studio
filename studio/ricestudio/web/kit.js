// ---------------------------------------------------------------- controls
// a switch: the knob is the moon; on = it glows
function toggle(on, change, label) { const b = el("button.sw", { role: "switch", "aria-checked": !!on, "aria-label": label || null, onclick: () => { const v = b.getAttribute("aria-checked") !== "true"; b.setAttribute("aria-checked", v); change && change(v) } }, el("i")); return b }
// a slider: a halftone ramp, small dots to big ones; a real range input lies on top, so keys and screen readers work
function slider(v, a, b, step, change, { fmt = x => x, w = 168, label } = {}) {
  const cv = el("canvas"), out = el("output"), n = 19, inp = el("input", { type: "range", min: a, max: b, step, value: v, "aria-label": label || null })
  const draw = () => { const k = (inp.value - a) / (b - a), c = fit(cv, w, 26), x0 = 9, x1 = w - 9, kx = x0 + (x1 - x0) * k; for (let i = 0; i < n; i++) { const u = i / (n - 1), x = x0 + (x1 - x0) * u; if (Math.abs(x - kx) < 10) continue; c.fillStyle = u <= k ? "#cdd7ff" : "#39436a"; c.beginPath(); c.arc(x, 13, 1 + 2.5 * u, 0, TAU); c.fill() } c.fillStyle = "#f4f6fb"; c.beginPath(); c.arc(kx, 13, 7.5, 0, TAU); c.fill(); out.textContent = fmt(+inp.value) }
  inp.addEventListener("input", () => { draw(); change && change(+inp.value) }); draw(); const s = el("span.sl", {}, out, el("span.slw", { style: `width:${w}px` }, cv, inp)); s.set = x => { inp.value = x; draw() }; return s
}
// one choice out of a few; the light pill slides
function seg(items, cur, change, { cls = "" } = {}) {
  const s = el("div.seg" + (cls ? "." + cls : ""), { role: "radiogroup" }, el("i")), put = inst => { const b = $("[aria-checked=true]", s), i = s.firstChild; if (!b || !b.offsetWidth) return; if (inst) i.style.transition = "none"; i.style.width = b.offsetWidth + "px"; i.style.transform = `translateX(${b.offsetLeft}px)`; if (inst) { i.offsetWidth; i.style.transition = "" } }
  items.forEach(([k, n]) => s.append(el("button", { role: "radio", "aria-checked": k === cur, onclick: e => { $$("[role=radio]", s).forEach(b => b.setAttribute("aria-checked", b === e.currentTarget)); put(); change && change(k) } }, n))); new ResizeObserver(() => put(true)).observe(s); s.set = k => { items.forEach(([q], i) => s.children[i + 1].setAttribute("aria-checked", q === k)); put() }; return s
}
// a button that shows the current choice and opens a list
function select(items, cur, change, { w, pic, label } = {}) {
  const at = k => items.find(i => i[0] === k) || items[0], t = el("span", at(cur)[1]), b = el("button.sel", { "aria-haspopup": "listbox", "aria-label": label || null, onclick: () => popover(b, close => el("div.list", { role: "listbox" }, items.map(([k, n, sub]) => el("button.li", { role: "option", "aria-selected": k === cur, onclick: () => { cur = k; t.textContent = n; close(); change && change(k) } }, pic && pic(k), el("span", {}, n, sub && el("small", sub)), k === cur && ico("check", 16)))), { w: w || 232 }) }, t, ico("down", 16)); b.set = k => { cur = k; t.textContent = at(k)[1] }; return b
}
function swatch(col, change, label) { const b = el("button.swa", { title: label, "aria-label": label, style: `--c:${col}`, onclick: () => popover(b, close => el("div.cols", {}, ["#ff6b4a", "#ff6f8d", "#ff8a3c", "#f2c97d", "#8fd6a4", "#5fd4c4", "#7fd4e0", "#7f9cf5", "#b8a5ff", "#f4f6fb", "#8792b3", "#0b0d13"].map(c => el("button.swa", { style: `--c:${c}`, "aria-label": c, onclick: () => { b.style.setProperty("--c", c); close(); change && change(c) } })), el("label.own", {}, el("input", { type: "color", value: b.style.getPropertyValue("--c").trim() || "#ffffff", oninput: e => { b.style.setProperty("--c", e.target.value); change && change(e.target.value) } }), "Your own colour")), { w: 232 }) }); b.set = c => b.style.setProperty("--c", c); return b }
const field = (name, control, sub) => el("div.fld", {}, el("span", {}, name, sub && el("small", sub)), control)
const group = (title, ...kids) => el("section.grp", {}, title && el("h3", title), ...kids)
// ---------------------------------------------------------------- popovers, dialogs, toasts
let popped = null
function closePop() { if (!popped) return; const { p, a, back, closed } = popped; popped = null; a.setAttribute("aria-expanded", "false"); p.classList.remove("on"); setTimeout(() => p.remove(), 180); if (back) a.focus({ preventScroll: true }); closed?.() }
function popover(anchor, fill, { w = 260, right, closed } = {}) {
  if (popped) { const same = popped.a === anchor; closePop(); if (same) return }
  const p = el("div.pop", { style: `width:${Math.min(w, app.clientWidth - 20)}px` })
  p.append(fill(() => { if (popped) popped.back = true; closePop() })); app.append(p); popped = { p, a: anchor, right, closed }; placePop()
  anchor.setAttribute("aria-expanded", "true"); requestAnimationFrame(() => p.classList.add("on"))
  p.addEventListener("keydown", e => { const f = $$("button,input", p), i = f.indexOf(document.activeElement); if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); f[(i + (e.key === "ArrowDown" ? 1 : -1) + f.length) % f.length]?.focus() } })
  return p
}
// its own step, so that a list that fills up later can be placed again
function placePop() {
  if (!popped) return
  const { p, a, right } = popped, A = boxOf(app), r = boxOf(a), pw = p.offsetWidth, ph = p.offsetHeight, x = clamp(right ? r.right - pw : r.left, 10, A.width - pw - 10)
  const up = r.bottom + 8 + ph > A.height - 10 && r.top > A.height - r.bottom, y = up ? Math.max(10, r.top - ph - 8) : Math.min(r.bottom + 8, Math.max(10, A.height - ph - 10))
  p.style.left = x + "px"; p.style.top = y + "px"; p.style.transformOrigin = `${clamp(r.left + r.width / 2 - x, 12, pw - 12)}px ${up ? "100%" : "0"}`
}
const item = (ic, name, on, { sub, bad } = {}) => el("button.li" + (bad ? ".bad" : ""), { onclick: () => { closePop(); on && on() } }, ico(ic, 18), el("span", {}, name, sub && el("small", sub)))
function dialog(fill, { w = 440, closed } = {}) {
  closePop(); const back = document.activeElement, veil = el("div.veil", { onpointerdown: e => { if (e.target === veil) shut() } }), box = el("div.dlg", { role: "dialog", "aria-modal": "true", style: `width:${w}px` }); const shut = () => { veil.classList.remove("on"); setTimeout(() => veil.remove(), 220); back?.focus?.({ preventScroll: true }); dialog.shut = null; closed?.() }
  dialog.shut = shut; box.append(...[fill(shut)].flat().filter(Boolean)); veil.append(box); app.append(veil); requestAnimationFrame(() => veil.classList.add("on")); (($("input", box) || $(".hot", box))?.focus({ preventScroll: true })); return shut
}
// a message at the bottom; hold: it stays until the returned function is called
let toastT
function toast(msg, act, on, hold) {
  $(".toast")?.remove(); clearTimeout(toastT)
  const t = el("div.toast", { role: "status" }, el("i"), el("span", msg), act && el("button", { onclick: () => { t.remove(); on?.() } }, act))
  const away = () => { t.classList.remove("on"); setTimeout(() => t.remove(), 300) }
  app.append(t); requestAnimationFrame(() => t.classList.add("on")); if (!hold) toastT = setTimeout(away, act ? 10000 : 6000)
  return away
}
addEventListener("pointerdown", e => { if (popped && !popped.p.contains(e.target) && !popped.a.contains(e.target)) closePop() }, true)
addEventListener("keydown", e => { if (e.key === "Escape") { if (popped) { popped.back = true; closePop() } else if (dialog.shut) dialog.shut(); else showAll(null) } })
