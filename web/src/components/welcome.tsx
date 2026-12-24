import { useMutation, useQuery } from "@tanstack/react-query"
import { Bell, EyeOff, Globe, LoaderCircle } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import { Row } from "@/components/row"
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
import { errorText, t, useLocale } from "@/lib/i18n"

/** Asked once, before anything is scanned. Nothing is switched on for the streamer. */
export function Welcome() {
  const locale = useLocale()
  const { data: profile } = useQuery(get<Profile>("/profile"))
  const { data: health, isPending } = useQuery(get<Health>("/health"))
  const [agreed, setAgreed] = useState(false)
  const [notify, setNotify] = useState(false)
  const start = useMutation({
    mutationFn: () =>
      saveProfile(() => ({ agreed: true, notify: notify ? locale : "" })),
    onError: (e) => toast.error(errorText(e)),
  })
  return (
    // no way around it: Escape asks to close, and nobody listens
    <AlertDialog open={!!profile && !profile.agreed && !isPending}>
      <AlertDialogContent className="max-h-[calc(100svh-2rem)] max-w-[calc(100%-2rem)]! gap-5 overflow-y-auto p-6 sm:max-w-md!">
        <div>
          <img src="/icon.svg" alt="" className="size-11" />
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
        </div>
        <label className="flex cursor-pointer items-start gap-3 text-sm">
          <Checkbox checked={agreed} onCheckedChange={setAgreed} />
          <span>
            {t("agree")}
            <span className="mt-1 block text-muted-foreground">
              {t("agreeHint")}
            </span>
          </span>
        </label>
        <Button
          className="h-11"
          disabled={!agreed || start.isPending}
          onClick={() => start.mutate()}
        >
          {start.isPending && <LoaderCircle className="animate-spin" />}
          {t("begin")}
        </Button>
      </AlertDialogContent>
    </AlertDialog>
  )
}
