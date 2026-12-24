import { Maximize, Pause, Play, Volume2, VolumeX } from "lucide-react"
import {
  useEffect,
  useRef,
  useState,
  type ReactNode,
  type RefObject,
} from "react"

import { Button } from "@/components/ui/button"
import { outputTime, sourceTime } from "@/lib/cuts"
import { clock } from "@/lib/format"
import { t } from "@/lib/i18n"
import { cn } from "@/lib/utils"

function seekTo(video: RefObject<HTMLVideoElement | null>, to: number) {
  if (video.current) video.current.currentTime = to
}

let wasMuted = false // stays as chosen from one clip to the next

export function useMuted() {
  const [muted, setMuted] = useState(wasMuted)
  const change = (next: boolean) => {
    wasMuted = next
    setMuted(next)
  }
  return [muted, change] as const
}

/** The one player of the panel: the picture is the caller's, the controls are always these. */
export function Player({
  video,
  parts,
  playing,
  muted,
  onToggle,
  onMuted,
  className,
  children,
}: {
  video: RefObject<HTMLVideoElement | null>
  /** the stretches of the file that are played */
  parts: [number, number][]
  playing: boolean
  muted: boolean
  onToggle: () => void
  onMuted: (muted: boolean) => void
  className?: string
  children: ReactNode
}) {
  const length = parts.reduce((sum, [a, b]) => sum + b - a, 0)
  const frame = useRef<HTMLDivElement>(null)
  const bar = useRef<HTMLInputElement>(null)
  const time = useRef<HTMLSpanElement>(null)

  // straight to the DOM: it changes every frame
  useEffect(() => {
    let id = 0
    const loop = () => {
      const v = video.current
      if (v && bar.current && time.current && length > 0) {
        const at = Math.min(outputTime(v.currentTime, parts), length)
        bar.current.value = String(at)
        bar.current.style.setProperty("--part", `${(at / length) * 100}%`)
        time.current.textContent = `${clock(at)} / ${clock(length)}`
      }
      id = requestAnimationFrame(loop)
    }
    loop()
    return () => cancelAnimationFrame(id)
  }, [video, parts, length])

  return (
    <div
      ref={frame}
      data-player
      className={cn("group @container relative size-full bg-black", className)}
      data-playing={playing || undefined}
    >
      {children}
      <span
        aria-hidden
        className={cn(
          "pointer-events-none absolute inset-0 m-auto grid size-16 place-items-center rounded-full bg-black/60 text-white transition-[opacity,scale] duration-200 ease-(--ease)",
          playing && "scale-90 opacity-0"
        )}
      >
        <Play className="size-6 translate-x-0.5 fill-current" />
      </span>
      <div className="absolute inset-x-0 bottom-0 flex flex-wrap items-center gap-1 bg-black/60 px-2 py-1 text-white transition-opacity duration-200 group-focus-within:opacity-100 group-hover:opacity-100 group-data-playing:opacity-0 group-data-playing:group-focus-within:opacity-100 group-data-playing:group-hover:opacity-100 pointer-coarse:opacity-100!">
        <Button
          data-play
          size="icon"
          variant="ghost"
          onClick={onToggle}
          aria-label={t(playing ? "pause" : "play")}
        >
          {playing ? (
            <Pause className="fill-current" />
          ) : (
            <Play className="fill-current" />
          )}
        </Button>
        <input
          ref={bar}
          type="range"
          aria-label={t("position")}
          className="scrub min-w-0 flex-1 @max-xs:order-first @max-xs:basis-full"
          min={0}
          max={length}
          step={0.1}
          defaultValue={0}
          onInput={(e) =>
            seekTo(video, sourceTime(Number(e.currentTarget.value), parts))
          }
        />
        <span
          ref={time}
          className="w-24 text-center text-xs whitespace-nowrap tabular-nums @max-xs:flex-1"
        />
        <Button
          size="icon"
          variant="ghost"
          aria-label={t(muted ? "unmute" : "mute")}
          onClick={() => onMuted(!muted)}
        >
          {muted ? <VolumeX /> : <Volume2 />}
        </Button>
        <Button
          size="icon"
          variant="ghost"
          aria-label={t("fullscreen")}
          onClick={() =>
            document.fullscreenElement
              ? void document.exitFullscreen()
              : void frame.current?.requestFullscreen?.()
          }
        >
          <Maximize />
        </Button>
      </div>
    </div>
  )
}
