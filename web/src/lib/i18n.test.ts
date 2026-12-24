import { beforeAll, expect, test, vi } from "vitest"

import type * as I18n from "./i18n"

let i18n: typeof I18n
beforeAll(async () => {
  const kept = new Map<string, string>()
  vi.stubGlobal("localStorage", {
    getItem: (k: string) => kept.get(k) ?? null,
    setItem: (k: string, v: string) => kept.set(k, v),
  })
  vi.stubGlobal("document", { documentElement: { lang: "" } })
  i18n = await import("./i18n")
})

const holes = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort()

test("both languages have a text with the same blanks for every key", () => {
  for (const key of i18n.KEYS) {
    i18n.setLocale("tr")
    const turkish = i18n.t(key)
    i18n.setLocale("en")
    const english = i18n.t(key)
    if (key !== "stage_") expect(turkish && english, key).toBeTruthy()
    expect(holes(turkish), key).toEqual(holes(english))
  }
})

test("an engine error is shown in words, an unknown one as it came", () => {
  i18n.setLocale("en")
  expect(i18n.errorText(new Error("bad_font"))).toMatch(/font/)
  expect(i18n.errorText(new Error("odd"))).toBe("odd")
})
