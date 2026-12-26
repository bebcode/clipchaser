import { ChevronDown } from "lucide-react"
import { useState } from "react"

import { Choice } from "@/components/choice"
import { Dictionary } from "@/components/dictionary"
import { Card, Row, SwitchRow } from "@/components/row"
import { SpeechModels } from "@/components/speech-models"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { t } from "@/lib/i18n"
import type { ProfileFields } from "@/lib/profile-form"
import { cn } from "@/lib/utils"

const LANGUAGES: Record<string, string> = {
  tr: "Türkçe",
  en: "English",
  de: "Deutsch",
  es: "Español",
  fr: "Français",
  pt: "Português",
  ar: "العربية",
  ru: "Русский",
}

/** From speech to text, and what is starred and bleeped in it. */
export function CaptionSettings({ form, set }: ProfileFields) {
  return (
    <>
      <Card>
        <Row label={t("language")} id="language">
          <Choice
            id="language"
            value={form.language}
            options={LANGUAGES}
            onChange={(v) => set("language", v)}
          />
        </Row>
        <Row label={t("dictionary")} hint={t("dictionaryHint")}>
          <Dictionary fixes={form.dictionary} />
        </Row>
      </Card>
      <Card>
        <SwitchRow
          id="censor"
          label={t("censor")}
          hint={t("censorHint")}
          checked={form.censor}
          onChange={(on) => set("censor", on)}
        />
        {form.censor && <CensorWords form={form} set={set} />}
        {form.censor && <BuiltinWords form={form} set={set} />}
      </Card>
      <Card title={t("model")}>
        <div className="p-3">
          <SpeechModels chosen={form.model} />
        </div>
      </Card>
    </>
  )
}

function CensorWords({ form, set }: ProfileFields) {
  const [words, setWords] = useState(form.censor_words.join(", "))
  return (
    <Row label={t("censorWords")} hint={t("censorWordsHint")} id="words">
      <Textarea
        id="words"
        rows={2}
        className="w-full"
        value={words}
        onChange={(e) => {
          setWords(e.target.value)
          set(
            "censor_words",
            e.target.value
              .split(/[,\n]/)
              .map((w) => w.trim())
              .filter(Boolean)
              .slice(0, 200)
          )
        }}
      />
    </Row>
  )
}

/** The list that comes with ClipChaser. Every word of it can be switched off. */
function BuiltinWords({ form, set }: ProfileFields) {
  const words = form.censor_builtin[form.language] ?? []
  const allowed = form.censor_allowed
  if (!words.length) return null
  return (
    <details className="group px-4 py-3">
      <summary className="flex min-h-8 cursor-pointer items-center rounded-md text-sm font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
        {t("builtinList", {
          n: words.filter((w) => !allowed.includes(w)).length,
          all: words.length,
        })}
        <ChevronDown className="ml-auto size-4 text-muted-foreground transition-transform group-open:rotate-180" />
      </summary>
      <p className="mt-1 text-sm text-muted-foreground">{t("builtinHint")}</p>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {words.map((word) => {
          const on = !allowed.includes(word)
          return (
            <Button
              key={word}
              size="sm"
              variant={on ? "secondary" : "ghost"}
              aria-pressed={on}
              className={cn(!on && "text-muted-foreground line-through")}
              onClick={() =>
                set(
                  "censor_allowed",
                  on ? [...allowed, word] : allowed.filter((w) => w !== word)
                )
              }
            >
              {word}
            </Button>
          )
        })}
      </div>
    </details>
  )
}
