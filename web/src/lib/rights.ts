import type { Clip } from "./api"

const NEAR = 600 // seconds: what was on the screen, or playing, is often still there

/** Why an undecided clip may belong to someone else: the picture looks like it, or the streamer said so about a moment
 *  close to it. */
export function maybeRights(clip: Clip, all: Clip[]) {
  if (clip.state !== "new") return null
  if (clip.foreign) return "seen"
  return all.some(
    (c) =>
      c.state === "rejected" &&
      c.reason === "rights" &&
      Math.abs(c.start - clip.start) <= NEAR
  )
    ? "near"
    : null
}
