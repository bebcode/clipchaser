import { useMutation } from "@tanstack/react-query"
import { ArrowRight, Plus, WandSparkles, X } from "lucide-react"
import { useRef, useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  api,
  queryClient,
  saveProfile,
  type Fix,
  type Profile,
} from "@/lib/api"
import { errorText, t } from "@/lib/i18n"
import { nudge } from "@/lib/nudge"

const key = (f: Fix) => `${f.heard}>${f.write}`

/** Names and known mistakes. Every line is saved at once. */
export function Dictionary({ fixes }: { fixes: Fix[] }) {
  const [write, setWrite] = useState("")
  const [heard, setHeard] = useState("")
  const field = useRef<HTMLInputElement>(null)
  const add = useMutation({
    mutationFn: (fix: Fix) =>
      api<Profile>("/profile/dictionary", { method: "POST", json: fix }),
    onSuccess: (saved) => {
      queryClient.setQueryData(["/profile"], saved)
      setWrite("")
      setHeard("")
    },
    onError: (e) => toast.error(errorText(e)),
  })
  const remove = useMutation({
    mutationFn: (fix: Fix) =>
      saveProfile((now) => ({
        dictionary: now.dictionary.filter((f) => key(f) !== key(fix)),
      })),
    onError: (e) => toast.error(errorText(e)),
  })
  const apply = useMutation({
    mutationFn: () =>
      api<{ changed: number }>("/profile/dictionary/apply", { method: "POST" }),
    onSuccess: ({ changed }) =>
      toast.success(
        changed
          ? t("dictionaryApplied", { n: changed })
          : t("dictionaryNothing")
      ),
    onError: (e) => toast.error(errorText(e)),
  })
  const submit = () => {
    if (write.trim()) add.mutate({ write: write.trim(), heard: heard.trim() })
    else nudge(field.current)
  }
  return (
    <div className="w-full space-y-3">
      {/* not a form: this sits inside the one of the settings */}
      <div
        className="flex flex-wrap items-center gap-2"
        onKeyDown={(e) => {
          if (e.key !== "Enter") return
          e.preventDefault()
          submit()
        }}
      >
        <Input
          className="min-w-36 flex-1"
          aria-label={t("heardAs")}
          placeholder={t("heardAs")}
          maxLength={60}
          value={heard}
          onChange={(e) => setHeard(e.target.value)}
        />
        <ArrowRight
          aria-hidden
          className="size-4 shrink-0 text-muted-foreground"
        />
        <Input
          className="min-w-36 flex-1"
          ref={field}
          aria-label={t("writeAs")}
          placeholder={t("writeAs")}
          maxLength={60}
          value={write}
          onChange={(e) => setWrite(e.target.value)}
        />
        <Button
          type="button"
          variant="secondary"
          disabled={add.isPending}
          onClick={submit}
        >
          <Plus /> {t("add")}
        </Button>
      </div>
      {fixes.length > 0 && (
        <>
          <ul className="flex flex-wrap gap-1.5">
            {fixes.map((f) => (
              <li
                key={key(f)}
                className="flex items-center gap-1.5 rounded-lg bg-secondary pl-3 text-sm"
              >
                {f.heard && (
                  <>
                    <span className="text-muted-foreground">{f.heard}</span>
                    <ArrowRight aria-hidden className="size-3.5" />
                  </>
                )}
                {f.write}
                <Button
                  type="button"
                  size="icon-sm"
                  variant="ghost"
                  aria-label={t("removeWord", { w: f.write })}
                  title={t("remove")}
                  onClick={() => remove.mutate(f)}
                >
                  <X />
                </Button>
              </li>
            ))}
          </ul>
          <Button
            type="button"
            variant="secondary"
            disabled={apply.isPending}
            onClick={() => apply.mutate()}
          >
            <WandSparkles /> {t("dictionaryApply")}
          </Button>
        </>
      )}
    </div>
  )
}
