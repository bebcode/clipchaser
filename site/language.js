// English is in the page, Turkish beside it in data-tr. Both pages use this.
export let turkish = false
const english = new Map()
let changed = () => {}

function speak(tr) {
  turkish = tr
  document.documentElement.lang = tr ? "tr" : "en"
  for (const e of document.querySelectorAll("[data-tr]")) {
    if (!english.has(e)) english.set(e, e.innerHTML)
    e.innerHTML = tr ? e.dataset.tr : english.get(e)
  }
  for (const e of document.querySelectorAll("[data-tr-label]")) {
    e.english ??= e.getAttribute("aria-label")
    e.setAttribute("aria-label", tr ? e.dataset.trLabel : e.english)
  }
  const other = document.querySelector("#language")
  other.textContent = tr ? "EN" : "TR"
  other.lang = tr ? "en" : "tr"
  other.setAttribute("aria-label", tr ? "Read in English" : "Türkçe oku")
  changed()
}

/** Shows the page in the reader's language. `then` runs now and after every change. */
export function start(then = changed) {
  changed = then
  document.querySelector("#language").onclick = () => {
    speak(!turkish)
    try {
      localStorage.language = turkish ? "tr" : "en"
    } catch {} // blocked storage: asked again next time
  }
  let kept
  try {
    kept = localStorage.language
  } catch {}
  speak((kept ?? navigator.language).startsWith("tr"))
}
