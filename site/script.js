import { turkish } from "./language.js"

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
const CALM = ["hey", "o/", "gg", "?", "+1", "hi", "lol", ":)", "..."]
const LOUD = {
  en: ["LMAO", "NO WAY", "KEKW", "WHAT", "CLIP THAT", "OMG", "HAHAHA", "BRO", "I'M CRYING", "LET'S GO", "W", "REWIND"],
  tr: ["AHAHA", "YOK ARTIK", "KEKW", "NE OLDU", "KLİPLE", "OHA", "ÖLDÜM", "ABİ NE", "HAYDAA", "GERİ SAR", "EFSANE", "KOPTUM"],
}
// lines to cut from: word, seconds, loudness. The quiet ones are the filler
const SAID = {
  en: [
    [
      ["So", 0.4, 60],
      ["ummm", 1, 20],
      ["I", 0.2, 55],
      ["open", 0.4, 65],
      ["the", 0.2, 50],
      ["door", 0.5, 80],
      ["uhhh", 1.3, 20],
      ["and", 0.3, 55],
      ["it's", 0.3, 65],
      ["my", 0.3, 80],
      ["MOM", 0.9, 100],
    ],
    [
      ["Chat", 0.4, 80],
      ["like", 0.6, 20],
      ["I", 0.2, 55],
      ["swear", 0.5, 80],
      ["hmmm", 1.2, 20],
      ["the", 0.2, 50],
      ["duck", 0.5, 85],
      ["is", 0.3, 65],
      ["FOLLOWING", 0.8, 100],
      ["ME", 0.6, 100],
    ],
    [
      ["One", 0.4, 65],
      ["more", 0.4, 65],
      ["game", 0.5, 75],
      ["uhhh", 1.2, 20],
      ["then", 0.3, 60],
      ["I", 0.2, 60],
      ["you know", 0.9, 20],
      ["go", 0.3, 70],
      ["to", 0.2, 55],
      ["SLEEP", 0.9, 100],
    ],
  ],
  tr: [
    [
      ["Şimdi", 0.4, 60],
      ["ıııı", 1, 20],
      ["kapıyı", 0.5, 65],
      ["bir", 0.2, 50],
      ["açtım", 0.5, 80],
      ["eee", 1.3, 20],
      ["karşımda", 0.6, 85],
      ["ANNEM", 0.9, 100],
    ],
    [
      ["Chat", 0.4, 80],
      ["şey", 0.7, 20],
      ["yemin", 0.4, 75],
      ["ederim", 0.4, 70],
      ["hmmm", 1.2, 20],
      ["bu", 0.2, 60],
      ["ördek", 0.5, 85],
      ["beni", 0.3, 75],
      ["TAKİP", 0.5, 100],
      ["EDİYOR", 0.7, 100],
    ],
    [
      ["Son", 0.3, 70],
      ["bir", 0.2, 60],
      ["oyun", 0.4, 75],
      ["ıııı", 1.2, 20],
      ["sonra", 0.4, 60],
      ["yani", 0.8, 20],
      ["kesin", 0.4, 80],
      ["UYUYORUM", 0.9, 100],
    ],
  ],
}
const FILLER = 25 // as quiet as this or quieter

const $ = (s) => document.querySelector(s)
const still = matchMedia("(prefers-reduced-motion: reduce)")
/* ---------- the 3D scenes: loaded after the page can already be read ---------- */
let scenes
function stopName() {
  const stopped = scenes?.isPaused() ?? still.matches
  const names = turkish ? ["Animasyonu durdur", "Animasyonu oynat"] : ["Pause the animation", "Play the animation"]
  $(".pause").classList.toggle("stopped", stopped)
  $(".pause").setAttribute("aria-label", names[+stopped])
}
// not before the page has settled: reading and pressing come first
const settled = new Promise((done) => {
  const idle = () => (window.requestIdleCallback ? requestIdleCallback(done, { timeout: 1500 }) : setTimeout(done, 200))
  if (document.readyState === "complete") idle()
  else addEventListener("load", idle, { once: true })
})
settled
  .then(() => import("./stage.js"))
  .then(async (loaded) => {
    await loaded.show(document.querySelectorAll("canvas"), turkish ? "tr" : "en")
    scenes = loaded
    left()
    stopName()
    for (const e of document.querySelectorAll("[name=look]")) {
      e.onchange = () => scenes.tell({ look: e.value })
      if (e.checked) e.onchange()
    }
    $(".pause").onclick = () => {
      scenes.tell({ paused: !scenes.isPaused() })
      stopName()
    }
  })
  .catch(() => document.body.classList.add("flat")) // no WebGL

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
/** One of the list by chance, but never the same twice in a row. */
let drawn
function another(list) {
  const rest = list.filter((v) => v !== drawn)
  return (drawn = rest[Math.floor(Math.random() * rest.length)])
}
let told = 0 // the second of the last bubble
let turn = 0
function say(where, loud) {
  const all = loud ? LOUD[turkish ? "tr" : "en"] : CALM
  turn += 1
  const e = Object.assign(document.createElement("span"), { textContent: another(all), className: loud ? "loud" : "" })
  e.style.left = `${Math.min(where * 100, 82)}%`
  e.style.setProperty("--up", `${-1 - (turn % 3) * 0.7}rem`)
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

/* ---------- cutting by words: a streamer says the line, clicked words fly out of it ---------- */
let story = 0
let cut = new Set()
let at = 0 // seconds into what is left of the line
let now = -1 // the word being said
const box = $(".cutter")
const MOOD = {
  bored: ["😴 Bored", "😴 Uykusu geldi"],
  better: ["🙂 Waking up", "🙂 Açılıyor"],
  happy: ["🤩 Now that is a clip!", "🤩 İşte klip bu!"],
  hurt: ["😢 We needed that word", "😢 O kelime lazımdı"],
  shock: ["😱 Gone!", "😱 Uçtu gitti!"],
}
const SHOCK = 900 // milliseconds
let mood = "bored" // the one that stays after a shock
let calm = 0 // the timer that ends the shock
const line = () => SAID[turkish ? "tr" : "en"][story]
const length = () => line().reduce((sum, [, seconds], i) => sum + (cut.has(i) ? 0 : seconds), 0)
const resting = () => scenes?.isPaused() ?? still.matches

function cutter() {
  cut = new Set()
  at = 0
  now = -1
  $(".film").replaceChildren(
    ...line().map(([, long, loud]) => {
      const e = document.createElement("i")
      e.style.setProperty("--long", long)
      e.style.setProperty("--loud", `${loud * 0.8}%`)
      e.classList.toggle("filler", loud <= FILLER)
      return e
    }),
    $(".needle") ?? Object.assign(document.createElement("span"), { className: "needle" }),
  )
  $("#words").replaceChildren(
    ...line().map(([word, , loud], i) => {
      const e = Object.assign(document.createElement("button"), { type: "button", textContent: word })
      e.classList.toggle("filler", loud <= FILLER)
      e.setAttribute("aria-pressed", "false")
      e.onclick = () => toggle(e, i)
      return e
    }),
  )
  left()
  voice(-1)
}
function toggle(e, i) {
  if (!cut.delete(i)) {
    cut.add(i)
    fly(e)
    if (!resting()) shock()
  }
  e.setAttribute("aria-pressed", cut.has(i))
  $(".film").children[i].classList.toggle("gone", cut.has(i))
  // go on from the word that is left after this one
  at = line().reduce((sum, [, seconds], k) => sum + (k < i && !cut.has(k) ? seconds : 0), 0)
  left()
}
/** The face, and the words under it that say the same. */
function feel(next) {
  scenes?.tell({ mood: next })
  const e = $(".mood")
  const text = MOOD[next][+turkish]
  if (e.textContent === text) return
  e.textContent = text
  e.dataset.mood = next
  if (!still.matches) e.animate([{ scale: 0.8 }, { scale: 1.08, offset: 0.5 }, { scale: 1 }], { duration: 320, easing: "ease-out" })
}
function shock() {
  clearTimeout(calm)
  feel("shock")
  calm = setTimeout(() => {
    calm = 0
    feel(mood)
  }, SHOCK)
}
/** A copy of the word is thrown out of the box and falls. */
function fly(e) {
  if (still.matches) return
  const [from, to] = [e.getBoundingClientRect(), box.getBoundingClientRect()]
  const copy = Object.assign(document.createElement("span"), { textContent: e.textContent, className: "thrown" })
  copy.style.left = `${from.left - to.left}px`
  copy.style.top = `${from.top - to.top}px`
  box.append(copy)
  const side = from.left + from.width / 2 > to.left + to.width / 2 ? -1 : 1
  copy.animate(
    [
      { transform: "none", easing: "cubic-bezier(0.2, 0.7, 0.4, 1)" },
      {
        transform: `translate(${side * 40}px, -90px) rotate(${side * 14}deg) scale(1.15)`,
        offset: 0.35,
        easing: "cubic-bezier(0.5, 0, 0.9, 0.5)",
      },
      { transform: `translate(${side * 110}px, 320px) rotate(${side * 75}deg)`, opacity: 0 },
    ],
    { duration: 950 },
  ).onfinish = () => copy.remove()
}
function left() {
  const n = (v) => v.toLocaleString(turkish ? "tr" : "en", { minimumFractionDigits: 1, maximumFractionDigits: 1 })
  const before = line().reduce((sum, [, seconds]) => sum + seconds, 0)
  const clean = line().every(([, , loud], i) => cut.has(i) === loud <= FILLER)
  $("#left").textContent =
    (turkish ? `${n(length())} saniye` : `${n(length())} seconds`) +
    (cut.size ? (turkish ? `, ${n(before - length())} saniye kısaldı.` : `, ${n(before - length())} shorter.`) : "") +
    (clean ? (turkish ? " Tertemiz!" : " Spotless!") : "")
  const wrong = line().some(([, , loud], i) => cut.has(i) && loud > FILLER)
  mood = wrong ? "hurt" : clean ? "happy" : cut.size ? "better" : "bored"
  if (!calm) feel(mood)
  $("#undo").hidden = !cut.size
}
/** Shows which word is being said: lit, written under the face, and heard in its mouth. */
function voice(i) {
  now = i
  ;[...$("#words").children].forEach((e, k) => e.classList.toggle("now", k === i))
  $(".spoken").textContent = i < 0 ? "" : line()[i][0].toLocaleUpperCase(turkish ? "tr" : "en")
  scenes?.tell({ loud: i < 0 ? 0 : line()[i][2] / 100 })
}
const REST = 0.9 // seconds of quiet before the line is said again
let saying = 0
let previous = 0
function speakLine(time) {
  saying = requestAnimationFrame(speakLine)
  const passed = Math.min(0.05, Math.max(0, time - previous) / 1000)
  previous = time
  const whole = length()
  if (!resting()) at = whole ? (at + passed) % (whole + REST) : 0
  let end = 0
  const i = line().findIndex(([, seconds], k) => !cut.has(k) && at < (end += seconds))
  if (i !== now) voice(i)
  $(".needle").style.left = `${whole ? Math.min(1, at / whole) * 100 : 0}%`
}
new IntersectionObserver(([e]) => {
  cancelAnimationFrame(saying)
  if (e.isIntersecting) saying = requestAnimationFrame(speakLine)
}).observe(box)
$("#undo").onclick = () => {
  cutter()
  $("#words button").focus()
}
$("#another").onclick = () => {
  story = (story + 1) % SAID.en.length
  cutter()
}

/* ---------- how long a scan takes: the same sum as kickMinutes in web/src/lib/format.ts ---------- */
function estimate() {
  const field = $("#hours")
  const hours = +field.value
  const minutes = Math.round(0.5 + hours * 4.1)
  const n = hours.toLocaleString(turkish ? "tr" : "en")
  field.style.setProperty("--at", `${((hours - field.min) / (field.max - field.min)) * 100}%`)
  $("#length").textContent = turkish ? `${n} saatlik yayın taranır:` : `A ${n} hour stream is scanned in`
  const [first, second] = turkish ? [`sadece ≈${minutes} `, "dakikada"] : [`just ≈${minutes} `, "minutes"]
  $("#minutes").replaceChildren(first, Object.assign(document.createElement("span"), { textContent: second }))
  field.setAttribute("aria-valuetext", turkish ? `${n} saat` : `${n} hours`)
}
$("#hours").oninput = estimate

estimate()
stopName()
cutter()
