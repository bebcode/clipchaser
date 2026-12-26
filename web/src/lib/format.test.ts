import { expect, test } from "vitest"

import { kickMinutes, precise } from "./format"

test("the estimate is close to the measured scans", () => {
  expect(kickMinutes(2737)).toBe(4) // 216 s
  expect(kickMinutes(16299)).toBe(19) // 1144 s
})

test("a minute is never 60 seconds", () => {
  expect(precise(59.94)).toBe("0:59.9")
  expect(precise(59.96)).toBe("1:00.0")
  expect(precise(185.25)).toBe("3:05.3")
})
