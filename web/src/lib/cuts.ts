import type { Edit } from "./api"

type Range = [number, number]

export const MOST_CUTS = 50 // EditIn in engine/clipchaser/api.py

// the same rules as kept_parts and output_time in engine/clipchaser/captions.py
export function keptParts({
  start,
  end,
  cuts,
}: Pick<Edit, "start" | "end" | "cuts">): Range[] {
  const parts: Range[] = []
  let at = start
  for (const [a, b] of [...(cuts ?? [])].sort((x, y) => x[0] - y[0])) {
    if (Math.min(a, end) - at > 0.05) parts.push([at, Math.min(a, end)])
    at = Math.max(at, b)
  }
  if (end - at > 0.05) parts.push([at, end])
  return parts
}

export function keptLength(edit: Pick<Edit, "start" | "end" | "cuts">) {
  return keptParts(edit).reduce((sum, [a, b]) => sum + b - a, 0)
}

/** Where a second of the source ends up in the finished clip. */
export function outputTime(at: number, parts: Range[]) {
  let passed = 0
  for (const [a, b] of parts) {
    if (at <= b) return passed + Math.max(0, at - a)
    passed += b - a
  }
  return passed
}

export function sourceTime(at: number, parts: Range[]) {
  for (const [a, b] of parts) {
    if (at <= b - a) return a + at
    at -= b - a
  }
  return parts.at(-1)?.[1] ?? 0
}

const QUIET = 1.5 // seconds without a word: shorter pauses belong to the joke
const BREATH = 0.3 // left on both sides, so no word loses its edge

/** The long pauses between words that are not cut yet. What follows the last word stays: it is the reaction. */
export function pauses(edit: Edit): Range[] {
  const inside = keptParts(edit)
  const said = edit.words
    .filter((w) => w.start >= edit.start && w.end <= edit.end)
    .sort((a, b) => a.start - b.start)
  const round = (v: number) => Math.round(v * 10) / 10
  const found: Range[] = []
  let spoken = said[0]?.end ?? 0
  for (const word of said.slice(1)) {
    const cut: Range = [round(spoken + BREATH), round(word.start - BREATH)]
    if (
      word.start - spoken >= QUIET &&
      inside.some(([a, b]) => a <= cut[0] && cut[1] <= b)
    )
      found.push(cut)
    spoken = Math.max(spoken, word.end)
  }
  return found
}
