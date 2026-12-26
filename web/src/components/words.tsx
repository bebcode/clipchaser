import { BookPlus } from "lucide-react"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import type { Edit, Word } from "@/lib/api"
import { keptLength, MOST_CUTS } from "@/lib/cuts"
import { precise } from "@/lib/format"
import { t } from "@/lib/i18n"
import { cn } from "@/lib/utils"

export const plain = (text: string) =>
  text.replace(/^[.,!?…"“”]+|[.,!?…"“”]+$/g, "")
const middle = (word: Word) => (word.start + word.end) / 2

/** Every spoken word: fix it, bleep it, or cut its moment out of the video. */
export function Words({
  edit,
  censoring,
  censored,
  onChange,
  onSeek,
  onBan,
  onLearn,
}: {
  edit: Edit
  censoring: boolean
  /** start times of the words the engine bleeps */
  censored: number[]
  onChange: (part: Partial<Edit>) => void
  onSeek: (to: number) => void
  onBan: (word: string) => void
  /** from now on write the heard word like this */
  onLearn: (heard: string, write: string) => void
}) {
  const [picked, setPicked] = useState<number | null>(null)
  const [fixed, setFixed] = useState<{
    start: number
    heard: string
    write: string
  } | null>(null)
  const { start, end, words } = edit
  const cuts = edit.cuts ?? []
  const cutOf = (word: Word) =>
    cuts.find(([a, b]) => a <= middle(word) && middle(word) <= b)
  const bleeped = (word: Word) =>
    censoring && (word.censor ?? censored.includes(word.start))
  const change = (word: Word, part: Partial<Word>) =>
    onChange({
      words: words.map((w) => (w === word ? { ...w, ...part } : w)),
    })

  const word = words.find((w) => w.start === picked)
  const cut = word && cutOf(word)
  const without = word && {
    cuts: [...cuts, [word.start, word.end] as [number, number]],
  }
  return (
    <div className="space-y-2">
      <div className="flex max-h-72 flex-wrap gap-1 overflow-y-auto rounded-lg border bg-card p-2">
        {words.map((w, i) => {
          if (w.end <= start || w.start >= end) return null
          return (
            <input
              key={`${w.start}-${i}`}
              aria-label={`${precise(Math.max(0, w.start - start))} ${w.text}${bleeped(w) ? `, ${t("censored")}` : ""}`}
              className={cn(
                "field-sizing-content h-8 min-w-6 rounded-md bg-transparent px-1.5 text-center outline-none hover:bg-accent focus:bg-accent focus:ring-2 focus:ring-ring pointer-coarse:h-10",
                w.start === picked && "bg-accent",
                bleeped(w) &&
                  "text-destructive underline decoration-dotted underline-offset-4",
                cutOf(w) && "line-through opacity-45"
              )}
              maxLength={80}
              defaultValue={w.text}
              onFocus={() => {
                setPicked(w.start)
                onSeek(w.start + 0.02)
              }}
              onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
              onBlur={(e) => {
                const text = e.target.value.trim()
                if (!text) onChange({ words: words.filter((x) => x !== w) })
                else if (text !== w.text) {
                  change(w, { text })
                  // corrected twice: what was heard is still the first one
                  const heard = fixed?.start === w.start ? fixed.heard : w.text
                  setFixed({ start: w.start, heard, write: text })
                }
              }}
            />
          )
        })}
      </div>
      {fixed && plain(fixed.heard) !== plain(fixed.write) && (
        <div className="flex animate-in flex-wrap items-center gap-2 rounded-lg bg-secondary/60 py-1.5 pr-1.5 pl-3 duration-200 fade-in-0">
          <p className="min-w-0 flex-1 truncate">
            <span className="text-muted-foreground line-through">
              {plain(fixed.heard)}
            </span>{" "}
            {plain(fixed.write)}
          </p>
          <Button
            size="sm"
            onClick={() => {
              onLearn(plain(fixed.heard), plain(fixed.write))
              setFixed(null)
            }}
          >
            <BookPlus /> {t("learnWord")}
          </Button>
        </div>
      )}
      {word ? (
        <div className="flex flex-wrap items-center gap-2" role="group">
          <Button
            size="sm"
            variant="secondary"
            onClick={() =>
              onChange({
                censor: true,
                words: words.map((w) =>
                  w === word
                    ? { ...w, censor: !bleeped(word) }
                    : censoring
                      ? w // only this word changes, also when the clip was uncensored
                      : { ...w, censor: false }
                ),
              })
            }
          >
            {t(bleeped(word) ? "uncensorWord" : "censorWord")}
          </Button>
          {!bleeped(word) && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                change(word, { censor: null })
                onBan(word.text)
              }}
            >
              {t("banWord")}
            </Button>
          )}
          {cut ? (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => onChange({ cuts: cuts.filter((c) => c !== cut) })}
            >
              {t("uncutWord")}
            </Button>
          ) : (
            <Button
              size="sm"
              variant="secondary"
              disabled={
                keptLength({ ...edit, ...without }) < 3 ||
                cuts.length >= MOST_CUTS
              }
              onClick={() => onChange(without!)}
            >
              {t("cutWord")}
            </Button>
          )}
        </div>
      ) : (
        <p className="flex min-h-7 items-center text-muted-foreground">
          {t("captionsHint")}
        </p>
      )}
    </div>
  )
}
