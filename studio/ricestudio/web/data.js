// What the painter draws from: palettes, looks and planets, filled from the presets that Rice Studio sends.
const TERM = {}, LOOKS = {}
const OUT = "out"       // the desktop as it is now, when another program changed it

// a look from webdata.look(), ready to be drawn
function takeLook(raw, key = raw.id) {
  TERM[key] = raw.term
  WORLDS[key] = worldOf(raw, key)
  return LOOKS[key] = {
    ...raw, key, world: key, term: key, wall: raw.wall.pic, wallName: raw.wall.name || "No wallpaper", scene: raw.wall.scene,
    ui: { ...raw.ui, dim: mix(raw.ui.text, raw.ui.win, .42) },
  }
}

// ---- a planet for every look, in its own colours
const hsl = h => {
  const [r, g, b] = hex(h).map(v => v / 255), hi = Math.max(r, g, b), lo = Math.min(r, g, b), d = hi - lo, l = (hi + lo) / 2
  const hue = !d ? 0 : hi === r ? ((g - b) / d + 6) % 6 : hi === g ? (b - r) / d + 2 : (r - g) / d + 4
  return [hue * 60, d ? d / (1 - Math.abs(2 * l - 1)) : 0, l]
}
const hueGap = (a, b) => Math.abs((a - b + 540) % 360 - 180)
const hashOf = s => [...s].reduce((h, ch) => (h * 31 + ch.codePointAt(0)) >>> 0, 7)
const BUILTIN = { night: "Lantern Tide", day: "Fjord Morning", moss: "Moss & Stone", slate: "Slate Bauhaus" }
function worldOf(raw, key) {
  if (BUILTIN[raw.builtin] === raw.term.name) return WORLDS["b:" + raw.builtin]
  const t = raw.term, main = t.accent, h = hsl(main), n = hashOf(key)
  // the ring: the colour of the palette that is furthest from the planet's own
  const ring = [raw.ui.accent, ...t.c.slice(1, 7)].map(c => [c, hsl(c)]).filter(([, q]) => q[1] > .22)
    .sort((a, b) => hueGap(b[1][0], h[0]) * b[1][1] - hueGap(a[1][0], h[0]) * a[1][1])[0]?.[0] || t.fg
  const lifted = h[2] < .45 ? mix(main, "#ffffff", .3) : main
  return {
    body: [mix(lifted, "#ffffff", .5), mix(lifted, "#101528", .22), mix(lifted, "#0a0e1e", .74), mix(lifted, "#05060c", .9)],
    lo: mix(lifted, "#0a0d1c", .42), hi: mix(lifted, "#ffffff", .86), ring: hsl(ring)[2] < .4 ? mix(ring, "#ffffff", .35) : ring,
    tilt: n % 47 - 23, glow: lifted, L: [[-.6, -.6, .5], [-.9, -.2, .2], [-.3, -.5, .8], [.6, -.6, .5]][n % 4],
  }
}

// ---- pictures: small ones for the cards, a few large ones for the stage
const IMG = {}, BIG = []
const picUrl = (token, w) => `rice://app/img/${encodeURIComponent(token)}?w=${w}`
const loadImg = src => new Promise((ok, no) => { const i = new Image(); i.crossOrigin = "anonymous"; i.onload = () => ok(i); i.onerror = () => no(new Error("picture " + src.slice(0, 80))); i.src = src })
const wallPic = token => token && (IMG[token] || IMG["s:" + token])
async function loadSmall(token, w = 480) {
  if (!token || IMG["s:" + token]) return
  try { IMG["s:" + token] = await loadImg(picUrl(token, w)) } catch (e) { console.warn(e.message) }
}
async function loadBig(token) {
  if (!token) return false
  const at = BIG.indexOf(token)
  if (at >= 0) { BIG.push(...BIG.splice(at, 1)); return false }
  try { IMG[token] = await loadImg(picUrl(token, 1920)) } catch (e) { return false }
  BIG.push(token)
  while (BIG.length > 6) delete IMG[BIG.shift()]
  return true
}
// a look that isn't one of the presets (a restore point, a preset while it is edited): drawn like the others, but not listed
function ownLook(raw, key) { const L = takeLook(raw, key); delete LOOKS[key]; return L }
// a small picture of a whole desktop, painted once and again when its wallpaper is there
const minis = new WeakMap()
function mini(L) {
  const old = minis.get(L), pic = !!wallPic(L.wall); if (old && old.pic === pic) return old.cv
  const w = 720, h = Math.round(w / clamp(L.ratio || 16 / 9, 1, 3.6)), cv = canvas(w, h)
  paintDesktop(cv.getContext("2d"), w, h, L); minis.set(L, { cv, pic }); return cv
}
const days = (a, b) => Math.round((new Date(a).setHours(0, 0, 0, 0) - new Date(b).setHours(0, 0, 0, 0)) / 864e5)
// "Today", "Yesterday", "Friday", "3 Dec"
function dayName(d) {
  const n = days(new Date(), d); if (n <= 0) return "Today"; if (n === 1) return "Yesterday"
  return n < 7 ? d.toLocaleDateString("en", { weekday: "long" }) : d.toLocaleDateString("en", { day: "numeric", month: "short", ...(d.getFullYear() !== new Date().getFullYear() && { year: "numeric" }) })
}
const clock = d => String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0")
