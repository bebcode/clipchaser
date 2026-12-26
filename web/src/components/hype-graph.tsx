import { Plus } from "lucide-react"
import { useMemo, useState, type PointerEvent } from "react"

import { Button } from "@/components/ui/button"
import type { Clip } from "@/lib/api"
import { clock } from "@/lib/format"
import { t } from "@/lib/i18n"

const W = 1000
const H = 100

function path(values: number[], top: number) {
  const step = W / values.length
  const points = values.map(
    (v, i) =>
      `${((i + 0.5) * step).toFixed(1)},${(H - (v / top) * (H - 6)).toFixed(1)}`
  )
  return `M0,${H} L${points.join(" L")} L${W},${H} Z`
}

/** How busy the chat was through the stream, with the picked moments drawn over it like a marker pen. */
export function HypeGraph({
  values,
  duration,
  clips,
  label,
  current,
  scanning,
  onAdd,
  onPick,
}: {
  values: number[]
  duration: number
  clips: Clip[]
  label: string
  /** the clip in the player */
  current?: Clip
  scanning?: boolean
  onAdd: (second: number) => void
  onPick: (clip: Clip) => void
}) {
  const [hover, setHover] = useState<number | null>(null)
  const [chosen, setChosen] = useState<number | null>(null)
  const top = useMemo(() => Math.max(...values, 0.001), [values])
  const area = useMemo(() => path(values, top), [values, top])
  const at = (e: PointerEvent<HTMLElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    return Math.min(
      duration,
      Math.max(0, ((e.clientX - box.left) / box.width) * duration)
    )
  }
  const left = (second: number) => `${(second / duration) * 100}%`
  const ticks = useMemo(() => {
    const step =
      [60, 300, 600, 1800, 3600, 7200].find((s) => duration / s <= 9) ?? 14400
    return Array.from(
      { length: Math.floor(duration / step) },
      (_, i) => (i + 1) * step
    ).filter((s) => s < duration * 0.97)
  }, [duration])
  const shown = chosen ?? hover
  // the engine fills the rest with zeros: the last busy point is how far it has read
  const read = values.findLastIndex((v) => v > 0) + 1
  const clipAt = (second: number) =>
    clips.find(
      (c) => c.state !== "rejected" && c.start <= second && second <= c.end
    )
  const over = hover !== null && chosen === null ? clipAt(hover) : undefined

  return (
    <figure className="select-none" aria-label={label}>
      <figcaption className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4 text-sm">
        <span className="font-medium">{label}</span>
        <span className="text-muted-foreground">{t("addHint")}</span>
      </figcaption>
      <div className="relative">
        <button
          type="button"
          aria-label={t("addHint")}
          className="relative block h-24 w-full touch-pan-y overflow-hidden rounded-xl bg-card outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          onPointerMove={(e) => setHover(at(e))}
          onPointerLeave={() => setHover(null)}
          onClick={(e) => {
            if (e.detail === 0) {
              // from the keyboard there is no pointer: start in the middle, then take what the arrows chose
              if (chosen !== null) onAdd(chosen)
              setChosen(chosen === null ? duration / 2 : null)
              return
            }
            const box = e.currentTarget.getBoundingClientRect()
            const second = Math.max(
              0,
              ((e.clientX - box.left) / box.width) * duration
            )
            const clip = clipAt(second)
            setChosen(clip ? null : second)
            if (clip) onPick(clip)
          }}
          onKeyDown={(e) => {
            const move = { ArrowLeft: -30, ArrowRight: 30 }[e.key]
            if (move)
              setChosen((c) =>
                Math.min(duration, Math.max(0, (c ?? duration / 2) + move))
              )
            if (e.key === "Escape") setChosen(null)
          }}
        >
          <svg
            viewBox={`0 0 ${W} ${H}`}
            preserveAspectRatio="none"
            className="absolute inset-0 size-full"
            aria-hidden
          >
            <defs>
              <clipPath id="picked">
                {clips
                  .filter((c) => c.state !== "rejected")
                  .map((c) => {
                    const width = Math.max(
                      ((c.end - c.start) / duration) * W,
                      5
                    )
                    return (
                      <rect
                        key={c.id}
                        x={((c.start + c.end) / 2 / duration) * W - width / 2}
                        width={width}
                        height={H}
                      />
                    )
                  })}
              </clipPath>
            </defs>
            <path d={area} className="fill-curve" />
            <g clipPath="url(#picked)">
              <rect width={W} height={H} className="fill-primary/15" />
              <path d={area} className="fill-primary" />
            </g>
          </svg>
          {scanning && read > 0 && (
            <span
              className="absolute inset-y-0 left-0 w-full transition-transform duration-1000 ease-linear"
              style={{
                transform: `translateX(${(read / values.length) * 100}%)`,
              }}
            >
              <span className="absolute inset-y-0 left-0 w-0.5 animate-pulse rounded-full bg-foreground" />
            </span>
          )}
          {current && (
            <span
              className="absolute inset-x-0 bottom-0 h-1 transition-transform duration-350 ease-(--ease)"
              style={{
                transform: `translateX(${((current.start + current.end) / 2 / duration) * 100}%)`,
              }}
            >
              <span className="absolute inset-y-0 left-0 w-6 -translate-x-1/2 rounded-full bg-foreground" />
            </span>
          )}
          {shown !== null && (
            <span
              className="absolute inset-y-0 w-px bg-foreground/70"
              style={{ left: left(shown) }}
            />
          )}
        </button>
        {shown !== null && (
          <div
            className="pointer-events-none absolute bottom-full z-10 mb-1.5"
            style={{
              left: left(shown),
              transform: `translateX(-${(shown / duration) * 100}%)`,
            }}
          >
            {chosen !== null ? (
              <Button
                size="sm"
                className="pointer-events-auto tabular-nums"
                onClick={() => {
                  onAdd(chosen)
                  setChosen(null)
                }}
              >
                <Plus /> {clock(chosen)} · {t("addMoment")}
              </Button>
            ) : (
              <span className="rounded-md bg-popover px-2 py-1 text-xs whitespace-nowrap tabular-nums">
                {over
                  ? `${over.title || clock(over.start)} · ${t("showClip")}`
                  : clock(shown)}
              </span>
            )}
          </div>
        )}
        <div
          className="relative mt-1.5 h-5 text-xs text-muted-foreground tabular-nums"
          aria-hidden
        >
          {ticks.map((s) => (
            <span
              key={s}
              className="absolute -translate-x-1/2"
              style={{ left: left(s) }}
            >
              {clock(s)}
            </span>
          ))}
        </div>
      </div>
      <ol className="sr-only" aria-label={t("hypeTable")}>
        {clips.map((c) => (
          <li key={c.id}>
            <button type="button" onClick={() => onPick(c)}>
              {clock(c.start)} – {clock(c.end)}
            </button>
          </li>
        ))}
      </ol>
    </figure>
  )
}

/** The same curve, small, for a list row. */
export function Sparkline({ values }: { values: number[] }) {
  const small = useMemo(() => {
    const size = Math.max(1, Math.floor(values.length / 80))
    return Array.from({ length: Math.floor(values.length / size) }, (_, i) =>
      Math.max(...values.slice(i * size, (i + 1) * size))
    )
  }, [values])
  if (!small.length) return null
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="none"
      className="h-3/4 w-full"
      aria-hidden
    >
      <path d={path(small, Math.max(...small, 0.001))} className="fill-curve" />
    </svg>
  )
}
