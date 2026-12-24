import { expect, test } from "vitest"

import { kickMinutes } from "./format"

test("the estimate is close to the measured scans", () => {
  expect(kickMinutes(2737)).toBe(4) // 216 s
  expect(kickMinutes(16299)).toBe(19) // 1144 s
})
