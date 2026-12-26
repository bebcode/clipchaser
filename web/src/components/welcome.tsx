import { useMutation, useQuery } from "@tanstack/react-query"
import { Bell, EyeOff, Globe, LoaderCircle, Power } from "lucide-react"
import { useRef, useState } from "react"
import { toast } from "sonner"

import { Row } from "@/components/row"
import { switchStartup } from "@/components/startup"
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Switch } from "@/components/ui/switch"
import { get, saveProfile, type Health, type Profile } from "@/lib/api"
import {
  errorText,
  localeKnown,
  setLocale,
  t,
  useLocale,
  type Locale,
} from "@/lib/i18n"
import { shake } from "@/lib/nudge"
import { cn } from "@/lib/utils"

const LANGUAGES: { value: Locale; label: string }[] = [
  { value: "en", label: "English" },
  { value: "tr", label: "Türkçe" },
]

/** Asked once, before anything is scanned. Nothing is switched on for the streamer. */
export function Welcome() {
  const locale = useLocale()
  const { data: profile } = useQuery(get<Profile>("/profile"))
  const { data: health, isPending } = useQuery(get<Health>("/health"))
  const [asked, setAsked] = useState(() => !localeKnown())
  const [agree, setAgreed] = useState<boolean>()
  const [tell, setNotify] = useState<boolean>()
  // agreed in another browser before: only the language is open
  const agreed = agree ?? !!profile?.agreed
  const notify = tell ?? !!profile?.notify
  const [starts, setStarts] = useState<boolean>()
  const startup = starts ?? !!health?.starts
  const [missed, setMissed] = useState(false) // pressed Start without agreeing
  const consent = useRef<HTMLLabelElement>(null)
  const start = useMutation({
    mutationFn: async () => {
      if (health?.can_start) await switchStartup(startup)
      return saveProfile(() => ({ agreed: true, notify: notify ? locale : "" }))
    },
    onSuccess: () => {
      setLocale(locale)
      setAsked(false)
      toast.success(t("allSet"), { description: t("allSetHint") })
    },
    onError: (e) => toast.error(errorText(e)),
  })
  return (
    // no way around it: Escape asks to close, and nobody listens
    <AlertDialog open={!!profile && (asked || !profile.agreed) && !isPending}>
      <AlertDialogContent className="max-h-[calc(100svh-2rem)] max-w-[calc(100%-2rem)]! gap-5 overflow-y-auto p-6 sm:max-w-md!">
        <div>
          <div className="flex items-center justify-between">
            <img src="/icon.svg" alt="" className="size-11" />
            <div
              role="radiogroup"
              aria-label="Language / Dil"
              className="flex rounded-lg bg-card p-1"
            >
              {LANGUAGES.map((l) => (
                <label
                  key={l.value}
                  className={cn(
                    "flex h-8 cursor-pointer items-center rounded-md px-3 text-sm text-muted-foreground transition-colors has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
                    locale === l.value && "bg-secondary text-foreground"
                  )}
                >
                  <input
                    type="radio"
                    name="welcome-language"
                    className="sr-only"
                    checked={locale === l.value}
                    onChange={() => setLocale(l.value)}
                  />
                  {l.label}
                </label>
              ))}
            </div>
          </div>
          <AlertDialogTitle className="mt-4 text-2xl font-semibold tracking-tight">
            {t("welcome")}
          </AlertDialogTitle>
          <AlertDialogDescription className="mt-1">
            {t("welcomeHint")}
          </AlertDialogDescription>
        </div>
        <div className="divide-y rounded-xl bg-card">
          <Row icon={EyeOff} label={t("stays")} hint={t("staysHint")} />
          <Row icon={Globe} label={t("connects")} hint={t("connectsHint")} />
          {health?.can_notify && (
            <Row
              icon={Bell}
              label={t("notify")}
              hint={t("notifyHint")}
              id="welcome-notify"
            >
              <Switch
                id="welcome-notify"
                checked={notify}
                onCheckedChange={setNotify}
              />
            </Row>
          )}
          {health?.can_start && (
            <Row
              icon={Power}
              label={t("startup")}
              hint={t("startupHint")}
              id="welcome-startup"
            >
              <Switch
                id="welcome-startup"
                checked={startup}
                onCheckedChange={setStarts}
              />
            </Row>
          )}
        </div>
        <label
          ref={consent}
          className="flex cursor-pointer items-start gap-3 text-sm"
        >
          <Checkbox
            checked={agreed}
            onCheckedChange={setAgreed}
            aria-invalid={(missed && !agreed) || undefined}
          />
          <span>
            {t("agree")}
            {missed && !agreed && (
              <span role="alert" className="mt-1 block rise text-destructive">
                {t("agreeMissing")}
              </span>
            )}
            <span className="mt-1 block text-muted-foreground">
              {t("agreeHint")}
            </span>
          </span>
        </label>
        <Button
          className="h-11"
          disabled={start.isPending}
          onClick={() => {
            if (agreed) return start.mutate()
            setMissed(true)
            shake(consent.current)
          }}
        >
          {start.isPending && <LoaderCircle className="animate-spin" />}
          {t("begin")}
        </Button>
      </AlertDialogContent>
    </AlertDialog>
  )
}
