// The page's side of the 3D scenes. They are drawn in a worker (scene.js), so they never hold up reading or scrolling.
const still = matchMedia("(prefers-reduced-motion: reduce)").matches
const worker = new Worker(new URL("./scene.js", import.meta.url), { type: "module" })
let paused = still
export const isPaused = () => paused

/** Changes what is drawn: { loud, mood, look, paused }. */
export function tell(what) {
  if ("paused" in what) paused = what.paused
  worker.postMessage({ tell: what })
}

/** Draws every canvas that asks for a scene. Rejects when the browser cannot. */
export function show(canvases, language) {
  canvases = [...canvases]
  const visible = new Set()
  const pixels = (c) => {
    const sharp = Math.min(devicePixelRatio, 2)
    return [Math.round(c.clientWidth * sharp), Math.round(c.clientHeight * sharp)]
  }
  worker.postMessage({ begin: { still, language } })
  canvases.forEach((c, id) => {
    const canvas = c.transferControlToOffscreen()
    worker.postMessage({ add: { id, name: c.dataset.scene, canvas, size: pixels(c) } }, [canvas])
  })
  const seen = new IntersectionObserver(
    (entries) => {
      for (const { target, isIntersecting } of entries) {
        if (isIntersecting) visible.add(target)
        else visible.delete(target)
        worker.postMessage({ visible: { id: canvases.indexOf(target), yes: isIntersecting } })
      }
    },
    { rootMargin: "200px" },
  )
  const sized = new ResizeObserver((entries) => {
    for (const { target } of entries) worker.postMessage({ size: { id: canvases.indexOf(target), size: pixels(target) } })
  })
  for (const c of canvases) {
    seen.observe(c)
    sized.observe(c)
  }

  // the canvases lie over their neighbours and let the pointer through, so the whole page is listened to
  let last
  let waiting = false
  const point = () => {
    waiting = false
    for (const c of visible) {
      const b = c.getBoundingClientRect()
      const [x, y] = [last.clientX - b.left - b.width / 2, last.clientY - b.top - b.height / 2]
      worker.postMessage({
        point: {
          id: canvases.indexOf(c),
          at: [(x / b.width) * 2, (-y / b.height) * 2],
          aim: last.pointerType === "mouse" && [(x / innerWidth) * 2, (y / innerHeight) * 2],
        },
      })
    }
  }
  const pointer = (e) => {
    last = e
    if (!waiting) requestAnimationFrame(point)
    waiting = true
  }
  addEventListener("pointerdown", pointer)
  addEventListener("pointermove", (e) => e.pointerType === "mouse" && pointer(e))

  return new Promise((done, failed) => {
    worker.onerror = failed
    worker.onmessage = ({ data }) => {
      if (data.failed) failed(new Error(data.failed))
      else if ("ready" in data) canvases[data.ready].classList.add("ready")
      else done()
    }
  })
}
