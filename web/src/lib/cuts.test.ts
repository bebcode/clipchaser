import { expect, test } from "vitest"

import { keptLength, keptParts, outputTime, sourceTime } from "./cuts"

const edit = {
  start: 10,
  end: 20,
  cuts: [
    [12, 14],
    [13, 15],
  ] as [number, number][],
}

test("overlapping cuts leave the rest once", () => {
  expect(keptParts(edit)).toEqual([
    [10, 12],
    [15, 20],
  ])
  expect(keptLength(edit)).toBe(7)
})

test("a time in the video leads back to its place in the footage", () => {
  const parts = keptParts(edit)
  for (const at of [0, 1.5, 2.5, 6.9])
    expect(outputTime(sourceTime(at, parts), parts)).toBeCloseTo(at)
  expect(outputTime(13, parts)).toBe(2) // inside a cut: where the video goes on
})
