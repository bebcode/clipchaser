import { useQuery } from "@tanstack/react-query"
import { useCallback, useEffect, useRef, type RefObject } from "react"

import {
  get,
  type ClipDetail,
  type Edit,
  type Font,
  type Profile,
} from "@/lib/api"
import { keptParts, outputTime } from "@/lib/cuts"
import { loadFonts } from "@/lib/fonts"
import { openingSound, playSound, setBeep, stopSound } from "@/lib/sounds"
import { drawStage } from "@/lib/stage"

function seekTo(video: RefObject<HTMLVideoElement | null>, to: number) {
  if (video.current) video.current.currentTime = to
}

/** The clip as the finished video will look and sound. */
export function Stage({
  video,
  clip,
  edit,
  profile,
  muted = false,
  autoPlay = false,
  onPlaying,
  onToggle,
}: {
  video: RefObject<HTMLVideoElement | null>
  clip: ClipDetail
  edit: Edit
  profile: Profile
  muted?: boolean
  autoPlay?: boolean
  onPlaying: (playing: boolean) => void
  onToggle: () => void
}) {
  const { data: fonts } = useQuery(get<Font[]>("/fonts"))
  const canvas = useRef<HTMLCanvasElement>(null)
  const latest = useRef({ clip, edit, profile, muted })
  const draw = useCallback(() => {
    const { clip, edit, profile } = latest.current
    if (canvas.current && video.current)
      drawStage(canvas.current, video.current, edit, clip.captions, profile)
  }, [video])
  useEffect(() => {
    latest.current = { clip, edit, profile, muted }
    openingSound(edit, profile)
    draw()
  }, [clip, edit, profile, muted, draw])
  useEffect(() => {
    if (fonts) void loadFonts(fonts).then(draw)
  }, [fonts, draw])
  useEffect(() => {
    const v = video.current
    if (!v) return
    let frame = 0
    const skip = () => {
      if (v.paused) return
      const { edit } = latest.current
      const next = keptParts(edit).find(([, b]) => v.currentTime < b)
      if (!next) {
        v.pause()
        seekTo(video, edit.start)
      } else if (!v.seeking && v.currentTime < next[0] - 0.02)
        seekTo(video, next[0]) // over a part that was cut out
      bleep()
    }
    const bleep = () => {
      const { clip, edit, profile, muted } = latest.current
      const at = v.currentTime
      const on =
        !v.paused &&
        (edit.censor ?? profile.censor) &&
        edit.words.some(
          (w) =>
            w.start <= at &&
            at < w.end &&
            (w.censor ?? clip.censored.includes(w.start))
        )
      v.muted = muted || on
      setBeep(on && !muted)
    }
    const loop = () => {
      skip()
      draw()
      if (!v.paused) frame = requestAnimationFrame(loop)
    }
    const play = () => {
      const { edit, profile, muted } = latest.current
      const { start, end } = edit
      const again = v.currentTime < start - 0.05 || v.currentTime >= end - 0.05
      if (again) seekTo(video, start)
      const sound = openingSound(edit, profile)
      if (
        sound &&
        !muted &&
        (again || outputTime(v.currentTime, keptParts(edit)) < 0.15)
      )
        playSound(sound, profile.own_sound).catch(() => {}) // the picture goes on without it
      onPlaying(true)
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(loop)
    }
    const pause = () => {
      stopSound()
      bleep()
      onPlaying(false)
    }
    const loaded = () => seekTo(video, latest.current.edit.start)
    v.addEventListener("play", play)
    v.addEventListener("pause", pause)
    v.addEventListener("seeked", draw)
    v.addEventListener("timeupdate", skip) // frames stop in a background tab
    v.addEventListener("loadeddata", loaded)
    if (v.readyState >= 2) loaded()
    return () => {
      stopSound()
      setBeep(false)
      cancelAnimationFrame(frame)
      v.removeEventListener("play", play)
      v.removeEventListener("pause", pause)
      v.removeEventListener("seeked", draw)
      v.removeEventListener("timeupdate", skip)
      v.removeEventListener("loadeddata", loaded)
    }
  }, [video, draw, onPlaying])
  return (
    <>
      <video
        ref={video}
        src={`/api/clips/${clip.id}/video`}
        preload="auto"
        autoPlay={autoPlay}
        playsInline
        className="pointer-events-none absolute size-px opacity-0"
      />
      <canvas
        ref={canvas}
        width={540}
        height={960}
        className="size-full"
        onClick={onToggle}
      />
    </>
  )
}
