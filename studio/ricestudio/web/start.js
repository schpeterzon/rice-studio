// ---------------------------------------------------------------- start
const FONTS_USED = ["400 14px Instrument", "600 14px Instrument", "700 40px Geist", "400 14px JBMono", "700 14px JBMono"]
const OS_ICON = { arch: "\uf303", cachyos: "\uf303", endeavouros: "\uf322", manjaro: "\uf312", fedora: "\uf30a", bazzite: "\uf30a", nobara: "\uf30a", debian: "\uf306", ubuntu: "\uf31b", linuxmint: "\uf30e", nixos: "\uf313", opensuse: "\uf314" }
async function boot(root) {
  const fonts = Promise.all([...FONTS_USED.map(f => document.fonts.load(f, "Aa╭❯")), document.fonts.load("14px Nerd", "\uf303\u{f0150}")])
  const d = await rice.call("start"); await fonts
  Object.assign(S, { user: d.user, host: d.host, allParts: d.parts, screens: d.screens, version: d.version, branch: d.branch, autoCheck: d.autoCheck, watch: d.watch, scenes: d.scenes, sceneColors: d.colors, fetchLists: d.fetch,
    osIcon: OS_ICON[d.distro] || (d.distro?.startsWith("opensuse") ? "\uf314" : "\uf31a"), usedId: d.used })
  takeHome(d)
  // the picture that is shown first, then the rest while the window is already there
  await Promise.race([loadSmall(LOOKS[S.sel]?.wall), new Promise(ok => setTimeout(ok, 1500))])
  root.classList.add("booting"); build(root); root.offsetWidth; root.classList.remove("booting")
  loadCards(); if (S.outside) outsidePicture()
  const [tab, more] = (d.open || "").split(":"); if (VIEW[tab] && tab !== "edit") go(tab, true); else if (LOOKS[tab]) { pick(tab); if (more) edit(tab, more) }
  setTimeout(checkLook, 1500); if (S.autoCheck) setTimeout(checkUpdate, 3000)
  rice.call("corners").then(corners).catch(() => {})
}
boot(document.getElementById("app")).catch(e => { console.error(e.message, e.stack); document.body.append("Rice Studio couldn't start: " + e.message) })
