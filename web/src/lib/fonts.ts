import type { Font } from "./api"

const USUAL = {
  id: "black",
  family: "Montserrat Black", // also in index.css, for the panel's own samples
  em: 1 / 1.562,
  baseline: 1.109 / 1.562 - 0.5,
  wide: 1,
}
const known = new Map([["black", USUAL]])

/** How to draw with a font of the engine. One that was deleted becomes the usual one, as in fonts.py. */
export const fontOf = (id: string) => known.get(id) ?? USUAL

export async function loadFonts(fonts: Font[]) {
  for (const id of known.keys())
    if (!fonts.some((f) => f.id === id)) known.delete(id)
  await Promise.all(
    fonts.map(async ({ id, em, baseline, wide }) => {
      if (known.has(id) && id !== "black") return
      const family = `clipchaser-${id}`
      const face = new FontFace(family, `url(/api/fonts/${id})`)
      try {
        document.fonts.add(await face.load())
        known.set(id, { id, family, em, baseline, wide })
      } catch {
        // drawn in the usual font
      }
    })
  )
}
