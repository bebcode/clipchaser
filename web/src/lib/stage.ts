import type { Box, Caption, CaptionStyle, Edit, Profile, Word } from "./api"
import { keptLength, keptParts, outputTime } from "./cuts"
import { fontOf } from "./fonts"

// the same numbers as engine/clipchaser/captions.py and render.py, in the 1080x1920 frame of the finished video
export const W = 1080
export const H = 1920
const CAM_H = 608
export const SUB_Y = { cam: 1500, blur: 1460, fill: 1400 }
export const HOOK_Y = { cam: 790, blur: 400, fill: 400 }
const HOOK_SIZE = 124
const HOOK_CHARS = 17
const HOOK_RISE = 140

export function inkOn(colour: string) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(colour.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.18 ? "#111111" : "#ffffff"
}

let points: HTMLCanvasElement | undefined
let tiny: HTMLCanvasElement | undefined
function thumbnail() {
  if (!tiny) {
    tiny = document.createElement("canvas")
    tiny.width = 27
    tiny.height = 48
  }
  return tiny
}

const HIDE = 48 // the same as in render.py

/** Copy a region given in 1920x1080 coordinates, whatever size the video really is. */
export function region(
  ctx: CanvasRenderingContext2D,
  video: HTMLVideoElement,
  from: number[],
  to: number[],
  hide: Box[] = []
) {
  const { videoWidth: vw, videoHeight: vh } = video
  const scale = Math.min(1920 / vw, 1080 / vh)
  const [x, y, w, h] = from
  const left = (1920 - vw * scale) / 2
  const top = (1080 - vh * scale) / 2
  ctx.drawImage(
    video,
    (x - left) / scale,
    (y - top) / scale,
    w / scale,
    h / scale,
    to[0],
    to[1],
    to[2],
    to[3]
  )
  for (const [hx, hy, hw, hh] of hide) {
    points ??= document.createElement("canvas")
    points.width = Math.max(2, Math.round(hw / HIDE))
    points.height = Math.max(2, Math.round(hh / HIDE))
    const few = points.getContext("2d")!
    few.imageSmoothingQuality = "high"
    region(few, video, [hx, hy, hw, hh], [0, 0, points.width, points.height])
    const sx = to[2] / w
    const sy = to[3] / h
    ctx.save()
    ctx.beginPath()
    ctx.rect(to[0], to[1], to[2], to[3])
    ctx.clip()
    ctx.drawImage(
      points,
      to[0] + (hx - x) * sx,
      to[1] + (hy - y) * sy,
      hw * sx,
      hh * sy
    )
    ctx.restore()
  }
}

function picture(
  ctx: CanvasRenderingContext2D,
  video: HTMLVideoElement,
  edit: Edit
) {
  ctx.fillStyle = "#000"
  ctx.fillRect(0, 0, W, H)
  if (edit.layout === "cam" && edit.cam) {
    let [x, y, w, h] = edit.cam
    const wide = W / CAM_H
    if (w / h > wide) {
      x += (w - h * wide) / 2
      w = h * wide
    } else {
      y += (h - w / wide) / 2
      h = w / wide
    }
    const gameH = H - CAM_H
    const cut = (1080 * W) / gameH
    region(ctx, video, [x, y, w, h], [0, 0, W, CAM_H], edit.hide)
    region(
      ctx,
      video,
      [(1920 - cut) * edit.game_x, 0, cut, 1080],
      [0, CAM_H, W, gameH],
      edit.hide
    )
  } else if (edit.layout === "fill") {
    const cut = (1080 * W) / H
    region(
      ctx,
      video,
      [(1920 - cut) * edit.game_x, 0, cut, 1080],
      [0, 0, W, H],
      edit.hide
    )
  } else {
    // scaling a very small copy back up is a cheap blur that every browser has
    const tiny = thumbnail()
    const small = tiny.getContext("2d")!
    const cut = (1080 * W) / H
    region(
      small,
      video,
      [(1920 - cut) / 2, 0, cut, 1080],
      [0, 0, tiny.width, tiny.height],
      edit.hide
    )
    ctx.imageSmoothingQuality = "high"
    ctx.drawImage(tiny, 0, 0, W, H)
    ctx.fillStyle = "rgb(0 0 0 / 0.25)"
    ctx.fillRect(0, 0, W, H)
    const height = (W * 9) / 16
    region(
      ctx,
      video,
      [0, 0, 1920, 1080],
      [0, (H - height) / 2 - 120, W, height],
      edit.hide
    )
  }
  if (edit.light) {
    // the picture screened over itself, twice: the same sum as lift() in render.py
    ctx.save()
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.globalCompositeOperation = "screen"
    ctx.globalAlpha = edit.light
    ctx.drawImage(ctx.canvas, 0, 0)
    ctx.drawImage(ctx.canvas, 0, 0)
    ctx.restore()
  }
}

const RISE = 46
/** How far `at` is on the way from a to b, 0 to 1. */
const ramp = (at: number, a: number, b: number) =>
  Math.min(1, Math.max(0, (at - a) / (b - a)))

function mix(from: string, to: string, part: number) {
  const [a, b] = [from, to].map((c) =>
    [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16))
  )
  return `rgb(${a.map((v, i) => v + (b[i] - v) * part).join(" ")})`
}

/** The spoken look of a word comes in 80 ms and leaves in 120, like tint() in captions.py. */
const said = (now: number, start: number, end: number, pace: number) =>
  ramp(now, start, start + 80 * pace) * (1 - ramp(now, end, end + 120 * pace))

/** What one word looks like `now`. Times in ms since the line appeared; the same movements as in captions.py. */
export function wordNow(
  { look, text, pace, strength }: CaptionStyle,
  now: number,
  start: number,
  end: number,
  colour: string
) {
  const zoom = (scale: number) => 1 + (scale - 1) * strength
  /** small, then a little too big, then as it stays */
  const grow = (small: number, big: number) =>
    zoom(small) +
    (zoom(big) - zoom(small)) * ramp(since, 0, 70 * pace) +
    (1 - zoom(big)) * ramp(since, 70 * pace, 150 * pace)
  const word = { scale: 1, alpha: 1, fill: text, glow: 0 }
  const since = now - start
  const speaking = since >= 0 && now < end
  if (look === "soft" || look === "panel" || look === "line" || look === "slam")
    word.fill = mix(text, colour, said(now, start, end, pace))
  if (look === "line")
    word.scale = 1 + 0.14 * strength * said(now, start, end, pace)
  if (look === "slam")
    word.scale =
      zoom(1.7) +
      (zoom(0.95) - zoom(1.7)) * ramp(now, 0, 110 * pace) +
      (1 - zoom(0.95)) * ramp(now, 110 * pace, 180 * pace)
  if (look === "pop") {
    if (since < 0) word.alpha = 0
    if (speaking) {
      word.fill = colour
      word.scale = grow(0.7, 1.12)
    }
  }
  if (look === "box" && speaking) {
    word.fill = inkOn(colour)
    word.scale = grow(0.8, 1.06)
  }
  if (look === "neon") {
    word.alpha = 0.435 + 0.565 * ramp(since, 0, 150 * pace)
    word.glow =
      ramp(since, 0, 50 * pace) -
      0.565 * ramp(since, 50 * pace, 90 * pace) +
      0.565 * ramp(since, 90 * pace, 150 * pace)
  }
  return word
}

/** ms between two letters, as type_step() in captions.py. */
const typeStep = (word: Word, start: number, end: number, pace: number) =>
  Math.min(
    60 * pace,
    (0.8 * Math.min((word.end - word.start) * 1000, end - start)) /
      Math.max(1, word.text.length)
  )

function subtitles(
  ctx: CanvasRenderingContext2D,
  caption: Caption,
  /** ms since the line appeared, when each word begins, and when the line ends */
  now: number,
  starts: number[],
  end: number,
  y: number,
  style: CaptionStyle,
  profile: Profile
) {
  const { look, pace, strength } = style
  const font = fontOf(style.font)
  const { size, words } = caption
  const colour = style.colour ?? profile.accent
  const until = (i: number) => starts[i + 1] ?? end
  ctx.save()
  ctx.font = `${size * font.em}px "${font.family}"`
  ctx.textAlign = "left"
  ctx.lineJoin = "round"
  ctx.strokeStyle = style.outline_colour
  if (look === "soft" || look === "panel")
    y += RISE * strength * (1 - ramp(now, 0, 180 * pace))
  if (look === "soft")
    ctx.globalAlpha =
      ramp(now, 0, 150 * pace) * (1 - ramp(now, end - 120 * pace, end))
  if (look === "slam") ctx.globalAlpha = ramp(now, 0, 60 * pace)
  const shown = ctx.globalAlpha
  const motion = words.map((_, i) =>
    wordNow(style, now, starts[i], until(i), colour)
  )
  const space =
    ctx.measureText(" ").width * (look === "slam" ? motion[0].scale : 1)
  const widths = words.map(
    (w, i) => ctx.measureText(w.text).width * motion[i].scale
  )
  const full = widths.reduce((a, b) => a + b, 0) + space * (words.length - 1)
  let x = (W - full) / 2
  if (look === "panel") {
    ctx.fillStyle = "#111"
    ctx.fillRect(x - 18, y - size / 2 - 18, full + 36, size + 36)
  }
  // words of different sizes stand on one baseline, and the line stays centred on y
  const down = font.baseline * size
  const base = y + down * Math.max(...motion.map((m) => m.scale))
  words.forEach((word, i) => {
    const { scale, alpha, fill, glow } = motion[i]
    const wide = widths[i] / scale
    ctx.save()
    ctx.globalAlpha = shown * alpha
    ctx.translate(x, base)
    if (look === "box" && now >= starts[i] && now < until(i)) {
      ctx.fillStyle = colour
      ctx.fillRect(
        -10,
        (-down - size / 2) * scale - 10,
        widths[i] + 20,
        size * scale + 20
      )
    }
    ctx.scale(scale, scale)
    const outline = style.outline * (look === "neon" ? 1 : 2)
    ctx.lineWidth = outline / scale
    const letters = (text: string) => {
      if (
        outline &&
        look !== "panel" &&
        !(look === "box" && fill !== style.text)
      )
        ctx.strokeText(text, 0, 0)
      ctx.fillText(text, 0, 0)
    }
    if (glow) {
      ctx.save()
      ctx.globalAlpha = shown * glow
      ctx.strokeStyle = ctx.shadowColor = colour
      ctx.shadowBlur = (24 * ctx.canvas.width) / W
      ctx.lineWidth = 16
      ctx.strokeText(word.text, 0, 0)
      ctx.restore()
    }
    ctx.fillStyle = fill
    if (look === "type") {
      const each = typeStep(word, starts[i], until(i), pace)
      const whole = profile.language === "ar" // joined letters cannot be drawn one by one
      const typed = Math.floor((now - starts[i]) / each + 1e-6) + 1
      if (now >= starts[i])
        letters(whole ? word.text : word.text.slice(0, typed))
    } else letters(word.text)
    if (look === "fill" && now >= starts[i]) {
      const stop = Math.min(
        until(i),
        starts[i] + Math.max(80, (word.end - word.start) * 1000)
      )
      ctx.beginPath()
      ctx.rect(0, -2 * size, wide * ramp(now, starts[i], stop), 4 * size)
      ctx.clip()
      ctx.fillStyle = colour
      ctx.fillText(word.text, 0, 0)
    }
    ctx.restore()
    x += widths[i] + space
  })
  ctx.restore()
}

function opening(
  ctx: CanvasRenderingContext2D,
  edit: Edit,
  layout: Edit["layout"],
  profile: Profile,
  /** ms since the clip began */
  now: number,
  playing: boolean
) {
  const lines = edit.hook
    .split("\n")
    .map((l) => l.trim().toLocaleUpperCase(profile.language))
    .filter(Boolean)
    .slice(0, 2)
  if (!lines.length) return
  const style = edit.hook_style ?? profile.hook
  const colour = style.colour ?? profile.accent
  const { family, em, baseline, wide } = fontOf(style.font)
  const full = Math.round(HOOK_SIZE * style.size)
  const chars = Math.floor(HOOK_CHARS / style.size / wide)
  const gone = Math.min(style.seconds, keptLength(edit)) * 1000
  // paused at the start: show the text where it stays, so it can be edited
  const since = playing ? now : Math.max(now, 220 * style.pace)
  const up = 120 * style.pace
  const still = 220 * style.pace
  let y = style.y ?? HOOK_Y[layout]
  ctx.save()
  if (style.enter !== "none") ctx.globalAlpha = 1 - ramp(now, gone - 220, gone)
  if (style.enter === "fade") ctx.globalAlpha *= ramp(since, 0, still)
  if (style.enter === "slide") {
    ctx.globalAlpha *= ramp(since, 0, up)
    y += HOOK_RISE * (1 - ramp(since, 0, still))
  }
  if (style.enter === "pop") {
    const scale =
      0.4 + 0.72 * ramp(since, 0, up) - 0.12 * ramp(since, up, still)
    ctx.translate(W / 2, y)
    ctx.scale(scale, scale)
    ctx.translate(-W / 2, -y)
  }
  const longest = Math.max(...lines.map((l) => l.length))
  const size = longest <= chars ? full : Math.floor((full * chars) / longest)
  ctx.font = `${size * em}px "${family}"`
  ctx.textAlign = "center"
  const boxes = lines.map((line, i) => ({
    line,
    y: y + (i - (lines.length - 1) / 2) * size,
    width: ctx.measureText(line).width + 40,
  }))
  if (style.look === "outline") {
    ctx.lineJoin = "round"
    ctx.lineWidth = 12
    ctx.strokeStyle = "#000"
    ctx.fillStyle = colour
    for (const b of boxes) {
      ctx.strokeText(b.line, W / 2, b.y + baseline * size)
      ctx.fillText(b.line, W / 2, b.y + baseline * size)
    }
  } else {
    ctx.fillStyle = colour
    for (const b of boxes)
      ctx.fillRect((W - b.width) / 2, b.y - size / 2 - 20, b.width, size + 40)
    ctx.fillStyle = inkOn(colour)
    for (const b of boxes) ctx.fillText(b.line, W / 2, b.y + baseline * size)
  }
  ctx.restore()
  if (style.flash && playing && now < 160) {
    ctx.fillStyle = `rgb(255 255 255 / ${0.69 * (1 - now / 160)})`
    ctx.fillRect(0, 0, W, H)
  }
}

export function drawStage(
  canvas: HTMLCanvasElement,
  video: HTMLVideoElement,
  edit: Edit,
  captions: Caption[],
  profile: Profile
) {
  const ctx = canvas.getContext("2d")
  if (!ctx || !video.videoWidth) return
  const layout = edit.layout === "cam" && !edit.cam ? "blur" : edit.layout
  const time = video.currentTime
  ctx.setTransform(canvas.width / W, 0, 0, canvas.height / H, 0, 0)
  picture(ctx, video, edit)
  if (profile.watermark && profile.name) {
    const font = fontOf("black")
    ctx.font = `${WATERMARK * font.em}px "${font.family}"`
    ctx.textAlign = "center"
    ctx.fillStyle = "rgb(255 255 255 / 0.56)"
    ctx.fillText(profile.name, W / 2, 1610 + font.baseline * WATERMARK)
  }
  if (edit.captions) {
    const now = captions.find((c) => c.start <= time && time < c.end)
    const style = edit.style ?? profile.style
    if (now) {
      const parts = keptParts(edit)
      const since = (t: number) =>
        (outputTime(t, parts) - outputTime(now.start, parts)) * 1000
      subtitles(
        ctx,
        now,
        since(time),
        now.words.map((w) => since(w.start)),
        since(now.end),
        style.y ?? SUB_Y[layout],
        style,
        profile
      )
    }
  }
  const { seconds } = edit.hook_style ?? profile.hook
  const at = outputTime(time, keptParts(edit))
  if (edit.hook_on !== false && at < seconds)
    opening(ctx, edit, layout, profile, at * 1000, !video.paused)
}
const WATERMARK = 48
