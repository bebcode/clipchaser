import { useMutation } from "@tanstack/react-query"
import { Check, Plus, X } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import { toastError } from "@/components/error-note"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  saveProfile,
  type CaptionStyle,
  type HookStyle,
  type Preset,
} from "@/lib/api"
import { fontOf } from "@/lib/fonts"
import { t } from "@/lib/i18n"
import { nudge } from "@/lib/nudge"
import { inkOn } from "@/lib/stage"
import { cn } from "@/lib/utils"

const same = (a: object, b: object) =>
  Object.entries(a).every(([k, v]) => v === (b as Record<string, unknown>)[k])

/** Captions and opening text together, under a name of the streamer's own. */
export function Presets({
  presets,
  style,
  hook,
  accent,
  onUse,
}: {
  presets: Preset[]
  style: CaptionStyle
  hook: HookStyle
  accent: string
  onUse: (preset: Preset) => void
}) {
  const [name, setName] = useState<string | null>(null)
  const save = useMutation({
    mutationFn: (change: (now: Preset[]) => Preset[]) =>
      saveProfile((now) => ({ presets: change(now.presets) })),
    onError: toastError,
  })
  const add = () => {
    const wanted = name?.trim()
    if (!wanted) return
    save.mutate(
      (now) => [
        ...now.filter((p) => p.name !== wanted),
        { name: wanted, style, hook },
      ],
      {
        onSuccess: () => {
          setName(null)
          toast.success(t("presetSaved", { name: wanted }))
        },
      }
    )
  }
  return (
    <div className="space-y-3 border-b pb-5">
      <h3 className="font-medium">{t("presets")}</h3>
      <div className="flex flex-wrap gap-2">
        {presets.map((p) => {
          const on = same(p.style, style) && same(p.hook, hook)
          const colour = p.style.colour ?? accent
          return (
            <span
              key={p.name}
              className={cn(
                "flex items-center rounded-lg border border-transparent bg-secondary/60",
                on && "border-foreground/70 bg-secondary"
              )}
            >
              <Button
                variant="ghost"
                aria-pressed={on}
                onClick={() => onUse(p)}
              >
                <span
                  aria-hidden
                  className="rounded-sm px-1 text-xs leading-5"
                  style={{
                    background: colour,
                    color: inkOn(colour),
                    fontFamily: `"${fontOf(p.style.font).family}"`,
                  }}
                >
                  Ağ
                </span>
                {p.name}
              </Button>
              <Button
                size="icon"
                variant="ghost"
                aria-label={t("presetRemove", { name: p.name })}
                title={t("remove")}
                disabled={save.isPending}
                onClick={() =>
                  save.mutate((now) => now.filter((x) => x.name !== p.name), {
                    onSuccess: () =>
                      toast(t("presetRemoved", { name: p.name }), {
                        action: {
                          label: t("undo"),
                          onClick: () => save.mutate((now) => [...now, p]),
                        },
                      }),
                  })
                }
              >
                <X />
              </Button>
            </span>
          )
        })}
        {name === null && presets.length < 20 && (
          <Button variant="secondary" onClick={() => setName("")}>
            <Plus /> {t("presetSave")}
          </Button>
        )}
      </div>
      {name !== null && (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            if (name.trim()) add()
            else nudge(e.currentTarget.querySelector("input"))
          }}
        >
          <Input
            autoFocus
            aria-label={t("presetName")}
            placeholder={t("presetName")}
            maxLength={24}
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => e.key === "Escape" && setName(null)}
          />
          <Button type="submit" disabled={save.isPending}>
            <Check /> {t("save")}
          </Button>
          <Button
            type="button"
            size="icon"
            variant="ghost"
            aria-label={t("cancel")}
            title={t("cancel")}
            onClick={() => setName(null)}
          >
            <X />
          </Button>
        </form>
      )}
      {!presets.length && name === null && (
        <p className="text-muted-foreground">{t("presetsHint")}</p>
      )}
    </div>
  )
}
