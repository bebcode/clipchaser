// An example stream, second by second: how much the chat writes, and the moments that stand out in it.
const HYPE = [
  0.58, 0.74, 0.65, 0.68, 0.52, 0.35, 0.47, 0.43, 0.49, 0.59, 0.4, 0.38, 0.39, 0.37, 0.69, 0.89, 1.07, 1.4, 1.51, 1.79, 2.18, 2.33, 2.55,
  2.47, 2.05, 1.76, 1.3, 1.02, 1.06, 1.0, 1.15, 1.35, 1.37, 1.62, 1.73, 1.67, 1.7, 1.36, 1.01, 0.79, 0.44, 0.43, 0.51, 0.45, 0.56, 0.46,
  0.3, 0.4, 0.38, 0.51, 0.73, 0.64, 0.65, 0.57, 0.4, 0.53, 0.54, 0.54, 0.64, 0.42, 0.32, 0.34, 0.26, 0.47, 0.59, 0.54, 0.62, 0.48, 0.42,
  0.59, 0.57, 0.69, 0.74, 0.52, 0.51, 0.45, 0.44, 0.74, 0.86, 1.04, 1.31, 1.39, 1.77, 2.24, 2.61, 3.15, 3.39, 3.41, 3.48, 3.25, 3.11, 3.03,
  2.68, 2.49, 2.26, 2.02, 2.21, 2.39, 2.6, 2.82, 2.53, 2.15, 1.7, 1.14, 0.97, 0.85, 0.69, 0.73, 0.51, 0.34, 0.38, 0.28, 0.43, 0.57, 0.46,
  0.52, 0.43, 0.35, 0.56, 0.59, 0.68, 0.77, 0.54, 0.49, 0.46, 0.38, 0.6, 0.66, 0.68, 0.86, 0.88, 1.13, 1.57, 1.83, 2.2, 2.3, 2.07, 1.93,
  1.59, 1.32, 1.26, 0.97, 0.8, 0.65, 0.33, 0.35, 0.37, 0.39, 0.61, 0.54, 0.47, 0.51, 0.39, 0.53, 0.69, 0.64, 0.72, 0.58, 0.37,
]
const PICKED = [
  [12, 43],
  [74, 109],
  [124, 146],
]
const CALM = ["hey", "o/", "gg", "?", "+1"]
const LOUD = {
  en: ["LMAO", "NO WAY", "KEKW", "WHAT", "CLIP THAT", "OMG"],
  tr: ["AHAHA", "YOK ARTIK", "KEKW", "NE OLDU", "KLİPLE", "OHA"],
}
// the clip to cut from: word, seconds, loudness
const SAID = {
  en: [
    ["So", 0.4, 40],
    ["um", 0.9, 20],
    ["I", 0.2, 45],
    ["open", 0.4, 60],
    ["the", 0.2, 45],
    ["door", 0.5, 75],
    ["uhh", 1.3, 20],
    ["and", 0.3, 50],
    ["it's", 0.3, 60],
    ["my", 0.3, 80],
    ["MOM", 0.8, 100],
  ],
  tr: [
    ["Şimdi", 0.4, 40],
    ["ııı", 0.9, 20],
    ["kapıyı", 0.5, 60],
    ["bir", 0.2, 45],
    ["açtım", 0.5, 75],
    ["şey", 0.5, 25],
    ["eee", 1.3, 20],
    ["karşımda", 0.6, 80],
    ["ANNEM", 0.8, 100],
  ],
}

const $ = (s) => document.querySelector(s)
const still = matchMedia("(prefers-reduced-motion: reduce)")

/* ---------- language: English is in the page, Turkish beside it ---------- */
let turkish = false
const english = new Map()
function speak(tr) {
  turkish = tr
  document.documentElement.lang = tr ? "tr" : "en"
  for (const e of document.querySelectorAll("[data-tr]")) {
    if (!english.has(e)) english.set(e, e.innerHTML)
    e.innerHTML = tr ? e.dataset.tr : english.get(e)
  }
  for (const [name, attribute] of [
    ["trLabel", "aria-label"],
    ["trAlt", "alt"],
    ["trSrc", "src"],
  ])
    for (const e of document.querySelectorAll("*"))
      if (e.dataset[name]) {
        e["en" + attribute] ??= e.getAttribute(attribute)
        e.setAttribute(attribute, tr ? e.dataset[name] : e["en" + attribute])
      }
  const other = $("#language")
  other.textContent = tr ? "EN" : "TR"
  other.lang = tr ? "en" : "tr"
  other.setAttribute("aria-label", tr ? "Read in English" : "Türkçe oku")
  document.title = tr ? "ClipChaser: yayın linkini ver, dikey klipleri al" : "ClipChaser: drop a stream link, get vertical clips"
  estimate()
  language()
  stopName()
  cutter()
}
$("#language").onclick = () => {
  speak(!turkish)
  try {
    localStorage.language = turkish ? "tr" : "en"
  } catch {} // blocked storage: asked again next time
}

/* ---------- the 3D scenes: loaded after the page can already be read ---------- */
let scenes
function stopName() {
  const stopped = scenes?.isPaused() ?? still.matches
  const names = turkish ? ["Animasyonu durdur", "Animasyonu oynat"] : ["Pause the animation", "Play the animation"]
  $(".pause").classList.toggle("stopped", stopped)
  $(".pause").setAttribute("aria-label", names[+stopped])
}
import("./scene.js")
  .then(async (loaded) => {
    await loaded.show(document.querySelectorAll("canvas"))
    scenes = loaded
    language()
    stopName()
    for (const e of document.querySelectorAll("[name=look]"))
      e.onchange = () => {
        scenes.phoneState.look = e.value
        scenes.repaint()
      }
    $(".pause").onclick = () => {
      scenes.pause(!scenes.isPaused())
      stopName()
    }
  })
  .catch(() => document.body.classList.add("flat")) // no WebGL
function language() {
  if (!scenes) return
  scenes.phoneState.language = turkish ? "tr" : "en"
  scenes.repaint()
}

/* ---------- the chat ---------- */
const graph = $("#graph")
const place = graph.querySelector("input")
const LAST = HYPE.length - 1
const highest = Math.max(...HYPE)
const area = (from, to) =>
  `M${from} 100` +
  HYPE.slice(from, to + 1)
    .map((v, i) => `L${from + i} ${(100 - (v / highest) * 96).toFixed(1)}`)
    .join("") +
  `L${to} 100Z`
graph.querySelector(".chat").setAttribute("d", area(0, LAST))
graph.querySelector(".picked").setAttribute("d", PICKED.map(([a, b]) => area(a, b)).join(""))
let told = 0 // the second of the last bubble
let turn = 0
function say(where, loud) {
  const all = loud ? LOUD[turkish ? "tr" : "en"] : CALM
  const e = Object.assign(document.createElement("span"), { textContent: all[turn++ % all.length], className: loud ? "loud" : "" })
  e.style.left = `${Math.min(where * 100, 82)}%`
  e.style.setProperty("--up", `${-1.5 - (turn % 3) * 0.9}rem`)
  e.style.setProperty("--turn", `${((turn % 5) - 2) * 4}deg`)
  e.onanimationend = () => e.remove()
  if (!still.matches) $(".says").append(e)
}
function look(at) {
  place.value = at
  graph.querySelector("#seen rect").setAttribute("width", at)
  graph.querySelector(".head-line").style.left = `${(at / LAST) * 100}%`
  const second = Math.round(at)
  const clock = `${Math.floor(second / 60)}:${String(second % 60).padStart(2, "0")}`
  const picked = PICKED.some(([a, b]) => at >= a && at <= b)
  if (Math.abs(second - told) > 3) {
    told = second
    say(at / LAST, picked)
  }
  place.setAttribute("aria-valuetext", clock + (picked ? (turkish ? ", seçilen an" : ", picked moment") : ""))
}
let sweep
const halt = () => cancelAnimationFrame(sweep)
place.oninput = () => {
  halt()
  look(+place.value)
}
graph.addEventListener("pointermove", (e) => {
  if (e.pointerType !== "mouse") return
  halt()
  const box = graph.getBoundingClientRect()
  look(Math.min(LAST, Math.max(0, ((e.clientX - box.left) / box.width) * LAST)))
})
look(still.matches ? LAST : 0)
if (!still.matches)
  new IntersectionObserver(
    ([e], self) => {
      if (!e.isIntersecting) return
      self.disconnect()
      const began = performance.now()
      const step = (now) => {
        const at = Math.min(1, Math.max(0, now - began) / 7000)
        look(at * LAST)
        if (at < 1) sweep = requestAnimationFrame(step)
      }
      sweep = requestAnimationFrame(step)
    },
    { threshold: 0.6 },
  ).observe(graph)

/* ---------- cutting by words ---------- */
let cut = new Set()
function cutter() {
  cut = new Set()
  const said = SAID[turkish ? "tr" : "en"]
  $(".film").replaceChildren(
    ...said.map(([, long, loud]) => {
      const e = document.createElement("i")
      e.style.setProperty("--long", long)
      e.style.setProperty("--loud", `${loud}%`)
      return e
    }),
  )
  $("#words").replaceChildren(
    ...said.map(([word], i) => {
      const e = Object.assign(document.createElement("button"), { type: "button", textContent: word })
      e.setAttribute("aria-pressed", "false")
      e.onclick = () => {
        if (!cut.delete(i)) cut.add(i)
        e.setAttribute("aria-pressed", cut.has(i))
        $(".film").children[i].classList.toggle("gone", cut.has(i))
        left(said)
      }
      return e
    }),
  )
  left(said)
}
function left(said) {
  const long = (keep) => said.reduce((sum, [, seconds], i) => sum + (keep(i) ? seconds : 0), 0)
  const n = (v) => v.toLocaleString(turkish ? "tr" : "en", { minimumFractionDigits: 1, maximumFractionDigits: 1 })
  const [now, before] = [long((i) => !cut.has(i)), long(() => true)]
  $("#left").textContent = turkish
    ? `${n(now)} saniye` + (cut.size ? `, ${n(before - now)} saniye kısaldı` : "")
    : `${n(now)} seconds` + (cut.size ? `, ${n(before - now)} shorter` : "")
  $("#undo").hidden = !cut.size
}
$("#undo").onclick = () => {
  cutter()
  $("#words button").focus()
}

/* ---------- how long a scan takes: the same sum as kickMinutes in web/src/lib/format.ts ---------- */
function estimate() {
  const field = $("#hours")
  const hours = +field.value
  const minutes = Math.round(0.5 + hours * 4.1)
  const n = hours.toLocaleString(turkish ? "tr" : "en")
  field.style.setProperty("--at", `${((hours - field.min) / (field.max - field.min)) * 100}%`)
  $("#length").textContent = turkish ? `${n} saatlik yayın taranır:` : `A ${n} hour stream is scanned in`
  $("#minutes").textContent = turkish ? `yaklaşık ${minutes} dakikada` : `about ${minutes} minutes`
  field.setAttribute("aria-valuetext", turkish ? `${n} saat` : `${n} hours`)
}
$("#hours").oninput = estimate

let kept
try {
  kept = localStorage.language
} catch {}
speak((kept ?? navigator.language).startsWith("tr"))
