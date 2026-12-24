import { expect, test } from "vitest"

import type { CaptionStyle, Look } from "./api"
import { fontOf } from "./fonts"
import { inkOn, wordNow } from "./stage"

const style = (part: Partial<CaptionStyle>): CaptionStyle => ({
  look: "pop",
  font: "black",
  size: 1,
  words: 3,
  y: null,
  colour: null,
  text: "#FFFFFF",
  capitals: true,
  outline: 6,
  outline_colour: "#000000",
  pace: 1,
  strength: 1,
  hold: 0.6,
  shift: 0,
  ...part,
})
const LOOKS: Look[] = [
  "pop",
  "slam",
  "line",
  "soft",
  "fill",
  "type",
  "neon",
  "box",
  "panel",
  "plain",
]
const at = (part: Partial<CaptionStyle>, now: number) =>
  wordNow(style(part), now, 100, 2000, "#FFD33D")

test("a word grows the way captions.py writes it", () => {
  expect(at({}, 100).scale).toBeCloseTo(0.7)
  expect(at({}, 170).scale).toBeCloseTo(1.12)
  expect(at({}, 250).scale).toBeCloseTo(1)
  expect(at({ pace: 2 }, 240).scale).toBeCloseTo(1.12) // twice as slow
  expect(at({ strength: 2 }, 170).scale).toBeCloseTo(1.24) // twice as far
})

test.each(LOOKS)("%s without strength never changes its size", (look) => {
  for (const now of [0, 60, 130, 180, 400])
    expect(at({ look, strength: 0 }, now).scale).toBeCloseTo(1)
})

test.each(LOOKS)("%s has settled when its movement is over", (look) => {
  const word = at({ look, pace: 3 }, 1000)
  expect(word.scale).toBeCloseTo(look === "line" ? 1.14 : 1)
  expect(word.alpha).toBeCloseTo(1)
})

test("a font that was deleted becomes the usual one", () => {
  expect(fontOf("own-gone")).toBe(fontOf("black"))
})

test("letters stay readable on every accent", () => {
  expect(inkOn("#FFD33D")).toBe("#111111")
  expect(inkOn("#1B1464")).toBe("#ffffff")
})
