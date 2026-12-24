import { useQuery } from "@tanstack/react-query"
import { Captions, Monitor, Smartphone } from "lucide-react"
import { useEffect, useMemo, useRef, useState, type RefObject } from "react"
import { toast } from "sonner"

import { Player, useMuted } from "@/components/player"
import { Stage } from "@/components/stage"
import { Button } from "@/components/ui/button"
import { api, get, type Clip, type ClipDetail, type Profile } from "@/lib/api"
import { keptParts } from "@/lib/cuts"
import { errorText, t } from "@/lib/i18n"
import { cn } from "@/lib/utils"

/** Plays one moment, and only that moment, out of the longer cut on disk: as the finished video, or as it was streamed. */
export function ClipPlayer({
  clip,
  autoPlay,
  finished,
  onFinished,
  canCaption,
}: {
  clip: Clip
  autoPlay: boolean
  /** show it as the finished video */
  finished: boolean
  onFinished: (finished: boolean) => void
  /** no words yet, and nobody is making them */
  canCaption: boolean
}) {
  const { data: detail } = useQuery({
    ...get<ClipDetail>(`/clips/${clip.id}`),
    enabled: finished,
  })
  const { data: profile } = useQuery(get<Profile>("/profile"))
  const edit = (finished && detail?.edit) || clip.edit
  const { start, end } = edit
  const parts = useMemo(
    () => (finished ? keptParts(edit) : [[start, end] as [number, number]]),
    [finished, edit, start, end]
  )
  const video = useRef<HTMLVideoElement>(null)
  const [playing, setPlaying] = useState(false)
  const [muted, setMuted] = useMuted()

  useEffect(() => {
    if (finished) return // Stage stops at the end by itself
    let id = 0
    const loop = () => {
      const v = video.current
      if (v && v.currentTime >= end && !v.paused) {
        v.pause()
        v.currentTime = start
      }
      id = requestAnimationFrame(loop)
    }
    loop()
    return () => cancelAnimationFrame(id)
  }, [start, end, finished])

  const toggle = () => {
    const v = video.current
    if (!v) return
    if (v.paused) void v.play()
    else v.pause()
  }
  return (
    <Player
      video={video}
      parts={parts}
      playing={playing}
      muted={muted}
      onToggle={toggle}
      onMuted={setMuted}
      className="animate-in duration-200 fade-in-0"
    >
      {!finished ? (
        <video
          ref={video}
          src={`/api/clips/${clip.id}/video`}
          poster={`/api/clips/${clip.id}/poster`}
          className="size-full object-contain"
          autoPlay={autoPlay}
          muted={muted}
          playsInline
          preload="metadata"
          onLoadedMetadata={(e) => (e.currentTarget.currentTime = start)}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onClick={toggle}
        />
      ) : (
        detail &&
        profile && (
          <div className="mx-auto aspect-[9/16] h-full max-w-full">
            <Stage
              video={video}
              clip={detail}
              edit={detail.edit}
              profile={profile}
              muted={muted}
              autoPlay={autoPlay}
              onPlaying={setPlaying}
              onToggle={toggle}
            />
          </div>
        )
      )}
      <div className="absolute inset-x-2 top-2 flex flex-wrap items-start justify-between gap-2">
        {finished && canCaption ? (
          <Button
            variant="secondary"
            onClick={() =>
              api(`/clips/${clip.id}/transcribe`, { method: "POST" }).catch(
                (e) => toast.error(errorText(e))
              )
            }
          >
            <Captions /> {t("transcribe")}
          </Button>
        ) : (
          <span />
        )}
        <div className="flex rounded-lg bg-black/60 p-0.5 text-white">
          {(
            [
              [true, "asVideo", Smartphone],
              [false, "asStream", Monitor],
            ] as const
          ).map(([value, label, Icon]) => (
            <Button
              key={label}
              size="sm"
              variant="ghost"
              aria-pressed={finished === value}
              className={cn(finished === value && "bg-white/20")}
              onClick={() => onFinished(value)}
            >
              <Icon /> {t(label)}
            </Button>
          ))}
        </div>
      </div>
    </Player>
  )
}

/** The finished file. */
export function ResultPlayer({
  video,
  src,
  length,
  onToggle,
}: {
  video: RefObject<HTMLVideoElement | null>
  src: string
  length: number
  onToggle: () => void
}) {
  const parts = useMemo<[number, number][]>(() => [[0, length]], [length])
  const [playing, setPlaying] = useState(false)
  const [muted, setMuted] = useMuted()
  return (
    <Player
      video={video}
      parts={parts}
      playing={playing}
      muted={muted}
      onToggle={onToggle}
      onMuted={setMuted}
    >
      <video
        ref={video}
        src={src}
        className="size-full"
        autoPlay
        playsInline
        muted={muted}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onClick={onToggle}
      />
    </Player>
  )
}
