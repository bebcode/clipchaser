import { expect, test } from "vitest"

import type { Clip } from "./api"
import { maybeRights } from "./rights"

const clip = (start: number, state: Clip["state"], reason?: Clip["reason"]) =>
  ({ start, state, reason }) as Clip

test("only undecided clips close to one with rights are marked", () => {
  const all = [
    clip(3000, "rejected", "rights"),
    clip(3500, "new"),
    clip(3550, "kept"),
    clip(3601, "new"),
    clip(9000, "rejected", "dull"),
    clip(9100, "new"),
  ]
  expect(all.filter((c) => maybeRights(c, all))).toEqual([all[1]])
})

test("a clip that looks like television is marked by itself", () => {
  const seen = { ...clip(10, "new"), foreign: true }
  expect(maybeRights(seen, [seen])).toBe("seen")
  expect(maybeRights({ ...seen, state: "kept" }, [])).toBe(null)
})

test("taking the rejection back takes the mark back", () => {
  const all = [clip(3000, "new", null), clip(3500, "new")]
  expect(all.some((c) => maybeRights(c, all))).toBe(false)
})
