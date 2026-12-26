import type { Clip } from "./api"
import { clock } from "./format"
import { t } from "./i18n"

/** What the check found, in words. Rights have their own mark (rights.ts); a rejected clip is done with. */
export function problemTexts(clip: Clip) {
  if (clip.state === "rejected") return []
  return (clip.problems ?? [])
    .filter((p) => p.kind !== "foreign")
    .map((p) =>
      [
        t(`problem_${p.kind}`),
        // as the player counts, from where the clip begins
        ...p.at.slice(0, 3).map((at) => clock(at - clip.edit.start)),
      ].join(" ")
    )
}
