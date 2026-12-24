import {
  useEffect,
  useRef,
  type KeyboardEvent,
  type PointerEvent,
  type RefObject,
} from "react"

import type { Edit } from "@/lib/api"
import { precise } from "@/lib/format"
import { t } from "@/lib/i18n"
import { cn } from "@/lib/utils"

const SHORTEST = 3 // seconds
const round = (v: number) => Math.round(v * 10) / 10

/** Draws pictures from the whole cut, one after another, without touching the player. */
function useFilmstrip(
  canvasRef: RefObject<HTMLCanvasElement | null>,
  src: string,
  length: number
) {
  useEffect(() => {
    const target = canvasRef.current
    const ctx = target?.getContext("2d")
    if (!target || !ctx) return
    const height = 112
    const width = Math.round((height * 16) / 9)
    const count = Math.max(4, Math.ceil((target.clientWidth * 2) / width))
    target.width = count * width
    target.height = height
    const film = document.createElement("video")
    film.muted = true
    film.preload = "auto"
    film.src = src
    let i = 0
    const next = () => {
      if (i < count) film.currentTime = ((i + 0.5) / count) * length
    }
    film.onloadeddata = next
    film.onseeked = () => {
      ctx.drawImage(film, i * width, 0, width, height)
      i += 1
      next()
    }
    return () => {
      film.onloadeddata = film.onseeked = null
      film.removeAttribute("src")
      film.load()
    }
  }, [canvasRef, src, length])
}

/** The whole cut as a strip of film. Drag the yellow ends to trim, anywhere else to look. */
export function Timeline({
  src,
  video,
  edit,
  length,
  onChange,
  onSeek,
}: {
  src: string
  video: RefObject<HTMLVideoElement | null>
  edit: Edit
  length: number
  onChange: (part: Partial<Edit>) => void
  onSeek: (to: number) => void
}) {
  const strip = useRef<HTMLDivElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const head = useRef<HTMLDivElement>(null)
  useFilmstrip(canvas, src, length)
  useEffect(() => {
    let frame = 0
    const loop = () => {
      if (head.current)
        head.current.style.transform = `translateX(${((video.current?.currentTime ?? 0) / length) * 100}%)`
      frame = requestAnimationFrame(loop)
    }
    loop()
    return () => cancelAnimationFrame(frame)
  }, [video, length])

  const at = (e: PointerEvent) => {
    const box = strip.current!.getBoundingClientRect()
    return Math.min(
      length,
      Math.max(0, ((e.clientX - box.left) / box.width) * length)
    )
  }
  const max = Math.floor(length * 10) / 10
  const move = (side: "start" | "end", to: number) => {
    const value = round(
      side === "start"
        ? Math.min(Math.max(0, to), edit.end - SHORTEST)
        : Math.max(Math.min(max, to), edit.start + SHORTEST)
    )
    onSeek(side === "start" ? value : value - 0.1)
    onChange({ [side]: value })
  }
  const left = (second: number) => `${(second / length) * 100}%`
  const handle = (side: "start" | "end") => (
    <div
      role="slider"
      tabIndex={0}
      aria-label={t(side === "start" ? "clipStart" : "clipEnd")}
      aria-valuemin={side === "start" ? 0 : round(edit.start + SHORTEST)}
      aria-valuemax={side === "start" ? round(edit.end - SHORTEST) : max}
      aria-valuenow={edit[side]}
      aria-valuetext={precise(edit[side])}
      className={cn(
        "absolute inset-y-0 z-10 grid w-4 cursor-ew-resize touch-none place-items-center bg-primary outline-none after:absolute after:-inset-x-2 after:inset-y-0 focus-visible:ring-3 focus-visible:ring-ring",
        side === "start" ? "right-full rounded-l-md" : "left-full rounded-r-md"
      )}
      onPointerDown={(e) => {
        e.stopPropagation()
        e.currentTarget.setPointerCapture(e.pointerId)
        video.current?.pause()
      }}
      onPointerMove={(e) => {
        if (e.currentTarget.hasPointerCapture(e.pointerId)) move(side, at(e))
      }}
      onKeyDown={(e: KeyboardEvent) => {
        const way = {
          ArrowLeft: -1,
          ArrowDown: -1,
          ArrowRight: 1,
          ArrowUp: 1,
        }[e.key]
        if (!way) return
        e.preventDefault()
        move(side, edit[side] + way * (e.shiftKey ? 1 : 0.1))
      }}
    >
      <span className="h-5 w-0.5 rounded-full bg-primary-foreground/70" />
    </div>
  )
  return (
    <div className="overflow-x-clip px-4 select-none">
      <div
        ref={strip}
        className="relative h-14 cursor-pointer touch-none"
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId)
          onSeek(at(e))
        }}
        onPointerMove={(e) => {
          if (e.currentTarget.hasPointerCapture(e.pointerId)) onSeek(at(e))
        }}
      >
        <canvas ref={canvas} className="size-full rounded-md bg-muted" />
        <div
          className="absolute inset-y-0 left-0 rounded-l-md bg-background/75"
          style={{ width: left(edit.start) }}
        />
        <div
          className="absolute inset-y-0 right-0 rounded-r-md bg-background/75"
          style={{ left: left(edit.end) }}
        />
        <div
          className="absolute inset-y-0 border-y-2 border-primary"
          style={{ left: left(edit.start), width: left(edit.end - edit.start) }}
        >
          {handle("start")}
          {handle("end")}
        </div>
        {/* a cut is a gap in the film */}
        {(edit.cuts ?? []).map(([a, b]) => (
          <div
            key={`${a}-${b}`}
            className="absolute -inset-y-px bg-background/90"
            style={{ left: left(a), width: left(b - a) }}
          />
        ))}
        <div
          ref={head}
          className="pointer-events-none absolute inset-x-0 -inset-y-1.5 z-20"
        >
          <span className="absolute inset-y-0 -left-px w-0.5 rounded-full bg-foreground" />
        </div>
      </div>
      {/* where somebody speaks */}
      <div className="relative mt-2 h-1" aria-hidden>
        {edit.words.map((w, i) => (
          <span
            key={i}
            className="absolute inset-y-0 rounded-full bg-curve"
            style={{ left: left(w.start), width: left(w.end - w.start) }}
          />
        ))}
      </div>
    </div>
  )
}
