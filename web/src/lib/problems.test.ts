import { beforeAll, expect, test, vi } from "vitest"

import type { Clip } from "./api"
import type * as Problems from "./problems"

let problemTexts: typeof Problems.problemTexts
beforeAll(async () => {
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: () => {} })
  vi.stubGlobal("document", { documentElement: { lang: "" } })
  const { setLocale } = await import("./i18n")
  setLocale("tr")
  problemTexts = (await import("./problems")).problemTexts
})

const clip = {
  state: "new",
  edit: { start: 15 },
  problems: [
    { kind: "swear", at: [54.7] },
    { kind: "foreign", at: [] },
    { kind: "dark", at: [] },
  ],
} as unknown as Clip

test("a problem says where it is in the clip, and rights are not said twice", () => {
  expect(problemTexts(clip)).toEqual([
    "Bipsiz küfür olabilir 0:40",
    "Çok karanlık",
  ])
})

test("an unchecked or rejected clip has nothing to say", () => {
  expect(problemTexts({ ...clip, problems: undefined })).toEqual([])
  expect(problemTexts({ ...clip, state: "rejected" })).toEqual([])
})
