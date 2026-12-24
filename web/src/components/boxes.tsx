import {
  useEffect,
  useRef,
  type KeyboardEvent,
  type PointerEvent,
  type RefObject,
} from "react"

import type { Box } from "@/lib/api"
import { region } from "@/lib/stage"
import { cn } from "@/lib/utils"

/** Boxes over the stream as it is where the preview stands. Each can be moved, and resized from its corner. */
export function Boxes({
  video,
  boxes,
  label,
  ratio,
  min,
  onChange,
}: {
  video: RefObject<HTMLVideoElement | null>
  boxes: Box[]
  label: string
  /** width to height, when it is fixed */
  ratio?: number
  /** smallest width and height */
  min: [number, number]
  onChange: (index: number, box: Box) => void
}) {
  const frame = useRef<HTMLDivElement>(null)
  const still = useRef<HTMLCanvasElement>(null)
  const drag = useRef<{ x: number; y: number; box: Box } | null>(null)
  useEffect(() => {
    const v = video.current
    if (!v) return
    const draw = () => {
      const ctx = still.current?.getContext("2d")
      if (ctx && v.videoWidth)
        region(ctx, v, [0, 0, 1920, 1080], [0, 0, 960, 540])
    }
    draw()
    const news = ["seeked", "timeupdate", "loadeddata"]
    news.forEach((name) => v.addEventListener(name, draw))
    return () => news.forEach((name) => v.removeEventListener(name, draw))
  }, [video])

  const moved = ([x, y, w, h]: Box, dx: number, dy: number): Box => [
    Math.round(Math.min(Math.max(0, x + dx), 1920 - w)),
    Math.round(Math.min(Math.max(0, y + dy), 1080 - h)),
    w,
    h,
  ]
  // the corner stops at the edge of the picture instead of pushing the box away
  const resized = ([x, y, w, h]: Box, dx: number, dy: number): Box => {
    const room = Math.min(1920 - x, ratio ? (1080 - y) * ratio : Infinity)
    const width = Math.round(Math.min(Math.max(w + dx, min[0]), room))
    const height = ratio
      ? Math.round(width / ratio)
      : Math.round(Math.min(Math.max(h + dy, min[1]), 1080 - y))
    return [x, y, width, Math.min(height, 1080 - y)]
  }
  const handlers = (index: number, change: typeof moved) => ({
    onPointerDown: (e: PointerEvent<HTMLElement>) => {
      e.stopPropagation()
      e.currentTarget.setPointerCapture(e.pointerId)
      drag.current = { x: e.clientX, y: e.clientY, box: boxes[index] }
    },
    onPointerMove: (e: PointerEvent<HTMLElement>) => {
      if (!drag.current || !frame.current) return
      e.stopPropagation()
      const { x, y, box } = drag.current
      const scale = 1920 / frame.current.clientWidth
      onChange(
        index,
        change(box, (e.clientX - x) * scale, (e.clientY - y) * scale)
      )
    },
    onPointerUp: () => {
      drag.current = null
    },
    onPointerCancel: () => {
      drag.current = null
    },
  })
  const keys = (e: KeyboardEvent, index: number) => {
    const step = {
      ArrowLeft: [-10, 0],
      ArrowRight: [10, 0],
      ArrowUp: [0, -10],
      ArrowDown: [0, 10],
    }[e.key]
    if (!step) return
    e.preventDefault()
    const [dx, dy] = step
    onChange(
      index,
      e.shiftKey
        ? resized(boxes[index], ratio ? dx || dy : dx, dy)
        : moved(boxes[index], dx, dy)
    )
  }
  const percent = (v: number, of: number) => `${(v / of) * 100}%`
  return (
    <div
      ref={frame}
      className="relative aspect-video touch-none overflow-hidden rounded-lg bg-black select-none"
    >
      <canvas
        ref={still}
        width={960}
        height={540}
        className="size-full opacity-70"
      />
      {boxes.map((box, i) => (
        <div
          key={i}
          role="group"
          tabIndex={0}
          aria-label={boxes.length > 1 ? `${label} ${i + 1}` : label}
          className="absolute cursor-move rounded-sm border-2 border-primary outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          style={{
            left: percent(box[0], 1920),
            top: percent(box[1], 1080),
            width: percent(box[2], 1920),
            height: percent(box[3], 1080),
          }}
          onKeyDown={(e) => keys(e, i)}
          {...handlers(i, moved)}
        >
          {boxes.length > 1 && (
            <span className="absolute top-0 left-0 rounded-br-sm bg-primary px-1 text-xs font-medium text-primary-foreground tabular-nums">
              {i + 1}
            </span>
          )}
          <span
            // inside the picture, where it would otherwise be cut off
            className={cn(
              "absolute grid size-8 cursor-nwse-resize place-items-center",
              box[0] + box[2] > 1880 ? "-right-2" : "-right-4",
              box[1] + box[3] > 1040 ? "-bottom-2" : "-bottom-4"
            )}
            {...handlers(i, resized)}
          >
            <span className="size-3.5 rounded-full bg-primary" />
          </span>
        </div>
      ))}
    </div>
  )
}
