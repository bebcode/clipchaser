/// <reference types="node" />
import { readFileSync } from "node:fs"

import { beforeAll, expect, test, vi } from "vitest"

import type * as Errors from "./errors"
import type * as I18n from "./i18n"

let i18n: typeof I18n
let errors: typeof Errors
beforeAll(async () => {
  vi.stubGlobal("localStorage", { getItem: () => "tr", setItem: () => {} })
  vi.stubGlobal("document", { documentElement: { lang: "" } })
  i18n = await import("./i18n")
  errors = await import("./errors")
})

const file = (path: string) =>
  readFileSync(new URL(`../../../${path}`, import.meta.url), "utf-8")

test("every error has a text, and a number of its own that the list explains", () => {
  const texts = i18n.KEYS.filter((k) => k.startsWith("err_"))
  expect(texts.map((k) => k.slice(4)).sort()).toEqual(
    Object.keys(errors.CODES).sort()
  )
  const numbers = Object.values(errors.CODES)
  expect(new Set(numbers).size).toBe(numbers.length)
  const list = file("docs/hata-kodlari.md")
  i18n.setLocale("tr")
  for (const [name, n] of Object.entries(errors.CODES))
    expect(list).toContain(`| CC-${n} | ${errors.describe(name).text} |`)
})

test("every code that the engine gives is known", () => {
  const engine = ["api", "cover", "fonts", "media", "models", "moments"]
    .concat(["place", "render", "sources", "speech", "updates", "worker"])
    .map((name) => file(`engine/clipchaser/${name}.py`))
    .join("\n")
  const given = engine.matchAll(
    /(?:MediaError|SourceError|PlaceError|UpdateError|HTTPException)\((?:\d+, )?"(\w+)"/g
  )
  for (const [, name] of given) expect(errors.CODES).toHaveProperty(name)
})

test("a text that nobody wrote for people is not shown", () => {
  const { text, code, detail, canReport } = errors.describe(
    new Error("KeyError: 'x'")
  )
  expect(code).toBe("CC-902")
  expect(text).not.toContain("KeyError")
  expect(detail).toBe("KeyError: 'x'")
  expect(canReport).toBe(true)
  expect(errors.describe("bad_link").canReport).toBe(false)
})
