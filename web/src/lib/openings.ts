import type { Edit, Profile, Stream, Word } from "./api"
import { keptParts } from "./cuts"

const ENDS = /[.!?…]+$/

/** The lines said in the clip most worth reading, best first. Nothing is made up: they are the streamer's own words. */
function lines(
  edit: Edit,
  censored: number[],
  maxWords: number,
  maxLetters: number
): string[] {
  const parts = keptParts(edit)
  const sentences: Word[][] = [[]]
  edit.words
    .filter((w) => parts.some(([a, b]) => w.start >= a && w.end <= b))
    .forEach((word, i, all) => {
      sentences.at(-1)!.push(word)
      const next = all[i + 1]
      if (ENDS.test(word.text) || (next && next.start - word.end > 0.8))
        sentences.push([])
    })
  const rated = new Map<string, number>()
  for (const words of sentences) {
    const text = words.map((w) => w.text).join(" ")
    if (words.length < 2 || words.length > maxWords || text.length > maxLetters)
      continue
    if (words.some((w) => censored.includes(w.start))) continue
    if (new Set(words.map((w) => w.text.toLowerCase())).size < words.length)
      continue
    const rate =
      (text.endsWith("?") ? 3 : text.endsWith("!") ? 1.5 : 0) +
      (/\d/.test(text) ? 2 : 0) +
      // a name in the middle of the sentence
      (words.slice(1).some((w) => /^\p{Lu}\p{Ll}/u.test(w.text)) ? 1 : 0) +
      (words.length >= 3 && words.length <= 5 ? 1 : 0)
    const line = text.replace(/[.,…]+$/, "")
    rated.set(line, Math.max(rate, rated.get(line) ?? 0))
  }
  return [...rated]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([line]) => line)
}

/** Short lines that can open the clip. */
export function openings(edit: Edit, censored: number[], language: string) {
  return lines(edit, censored, 7, 38).map((line) =>
    twoLines(line.toLocaleUpperCase(language))
  )
}

/** Names for the clip: the opening text the streamer wrote, then what is said. */
export function titles(edit: Edit, censored: number[], language: string) {
  const written = edit.hook.replace(/\s+/g, " ").trim()
  const said = lines(edit, censored, 14, 70).map(
    (line) => line[0].toLocaleUpperCase(language) + line.slice(1)
  )
  const seen = new Set<string>()
  return [written, ...said].filter((line) => {
    const same = line.toLocaleLowerCase(language)
    return line && !seen.has(same) && seen.add(same)
  })
}

/** Where the clip is from, then the streamer's own closing lines. In the language of the clip, not of the panel. */
export function description(
  stream: Pick<Stream, "platform" | "url" | "title" | "channel">,
  profile: Pick<Profile, "language" | "name" | "share_text">
) {
  const turkish = profile.language === "tr"
  const live = stream.platform !== "file"
  const who = stream.channel || profile.name
  const from = who && (turkish ? `${who} yayınından` : `From ${who}'s stream`)
  const page = live && channelPage(stream)
  return [
    // the name of a file says nothing to a viewer
    live && from && stream.title ? `${from}: ${stream.title}` : from,
    page && `${turkish ? "Canlı yayın" : "Live"}: ${page}`,
    profile.share_text.trim() && `\n${profile.share_text.trim()}`,
  ]
    .filter(Boolean)
    .join("\n")
    .trim()
}

/** The recording itself is gone after a few weeks, the channel is not. */
function channelPage({
  platform,
  url,
  channel,
}: Pick<Stream, "platform" | "url" | "channel">) {
  if (platform === "kick") {
    const slug = url.match(/kick\.com\/([\w-]+)\/videos/)?.[1]
    return slug && `https://kick.com/${slug}`
  }
  // a display name in other letters is not the address
  return /^\w+$/.test(channel) && `https://twitch.tv/${channel.toLowerCase()}`
}

/** Break a longer line where both halves are most alike. */
function twoLines(text: string) {
  if (text.length <= 14) return text
  const middle = text.length / 2
  const breaks = [...text.matchAll(/ /g)].map((m) => m.index)
  const at = breaks.reduce(
    (best, i) => (Math.abs(i - middle) < Math.abs(best - middle) ? i : best),
    breaks[0]
  )
  return `${text.slice(0, at)}\n${text.slice(at + 1)}`
}
