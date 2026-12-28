// The page's side of the connection to Rice Studio (webapp.py): questions go out, answers and events come in.
const rice = {
  n: 0, waiting: new Map(), listeners: {},
  call(name, ...args) {
    return new Promise((ok, no) => {
      const id = ++this.n
      this.waiting.set(id, [ok, no])
      window.webkit.messageHandlers.rice.postMessage(JSON.stringify({ id, name, args }))
    })
  },
  reply(id, result, error) {
    const [ok, no] = this.waiting.get(id) || []
    this.waiting.delete(id)
    if (error) no?.(new Error(error)); else ok?.(result)
  },
  on(event, fn) { (this.listeners[event] ||= []).push(fn) },
  push(event, value) { for (const fn of this.listeners[event] || []) fn(value) },
}
// the usual question: a failure is shown to the user, and the answer is null
const ask = (name, ...args) => rice.call(name, ...args).catch(e => {
  console.error(name, e.message); const m = e.message.replace(/[.\s]*$/, "") + "."
  if (m.length < 70 && !m.includes("\n")) toast(m)
  else toast("That did not work.", "Details", () => dialog(shut => [el("h2", "That did not work"), el("p.err", m), el("div.acts", {}, btn("Copy", () => { rice.call("copy_text", m); toast("Copied.") }), btn("Close", shut, { cls: "hot" }))], { w: 520 }))
  return null
})
