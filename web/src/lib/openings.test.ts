import { expect, test } from "vitest"

import type { Edit } from "./api"
import { description, openings, titles } from "./openings"

let at = 0
const say = (text: string) =>
  text.split(" ").map((word) => ({ text: word, start: at, end: (at += 0.5) }))
const words = [
  ...say("masayı kim çaldı abi?"),
  ...say("ilk gün bin lira verdim sana ve sen bunu şimdi söylüyorsun."),
  ...say("lanet olsun size."),
]
const edit = { start: 0, end: 60, hook: "", words } as unknown as Edit
const swear = [words.find((w) => w.text === "lanet")!.start]

test("the opening is short and loud, a title may be longer and is written normally", () => {
  expect(openings(edit, swear, "tr")).toEqual(["MASAYI KİM\nÇALDI ABİ?"])
  expect(titles(edit, swear, "tr")).toEqual([
    "Masayı kim çaldı abi?",
    "İlk gün bin lira verdim sana ve sen bunu şimdi söylüyorsun",
  ])
})

test("the streamer's own opening comes first, and once", () => {
  const own = { ...edit, hook: "MASAYI KİM\nÇALDI ABİ?" }
  expect(titles(own, swear, "tr")[0]).toBe("MASAYI KİM ÇALDI ABİ?")
  expect(titles(own, swear, "tr")).toHaveLength(2)
  expect(titles({ ...edit, words: [] }, [], "tr")).toEqual([])
})

const kick = {
  platform: "kick" as const,
  url: "https://kick.com/some-one/videos/01a2",
  title: "geldim da",
  channel: "Some One",
}
const profile = { language: "tr", name: "Kanalım", share_text: " #shorts " }

test("a description says where the clip is from and ends with the streamer's lines", () => {
  expect(description(kick, profile)).toBe(
    "Some One yayınından: geldim da\nCanlı yayın: https://kick.com/some-one\n\n#shorts"
  )
  expect(
    description(
      { ...kick, platform: "twitch", url: "", channel: "SomeOne" },
      { ...profile, language: "de", share_text: "" }
    )
  ).toBe("From SomeOne's stream: geldim da\nLive: https://twitch.tv/someone")
})

test("nothing is said that is not known", () => {
  const file = { platform: "file" as const, url: "", title: "x1", channel: "" }
  expect(description(file, profile)).toBe("Kanalım yayınından\n\n#shorts")
  expect(description(file, { ...profile, name: "", share_text: "" })).toBe("")
  expect(
    description({ ...kick, platform: "twitch", channel: "한국어" }, profile)
  ).not.toContain("twitch.tv")
})
