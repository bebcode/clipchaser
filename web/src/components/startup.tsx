import { useMutation, useQuery } from "@tanstack/react-query"
import { toast } from "sonner"

import { Appear } from "@/components/ui/appear"
import { Button } from "@/components/ui/button"
import { api, get, queryClient, type Health, type Profile } from "@/lib/api"
import { errorText, t } from "@/lib/i18n"

export const switchStartup = async (on: boolean) => {
  await api("/startup", { method: "PUT", json: { on } })
  queryClient.setQueryData<Health>(
    ["/health"],
    (h) => h && { ...h, starts: on }
  )
  queryClient.setQueryData<Profile>(
    ["/profile"],
    (p) => p && { ...p, startup_asked: true }
  )
}

export const useStartup = () =>
  useMutation({
    mutationFn: switchStartup,
    onError: (e) => toast.error(errorText(e)),
  })

/** Asked once. New users are asked in the welcome window, this is for everyone who was there before. */
export function StartupQuestion() {
  const { data: health } = useQuery(get<Health>("/health"))
  const { data: profile } = useQuery(get<Profile>("/profile"))
  const answer = useStartup()
  return (
    <Appear
      show={
        !!health?.can_start &&
        !health.starts &&
        !!profile?.agreed &&
        !profile.startup_asked
      }
    >
      <section
        aria-labelledby="startup-question"
        className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl bg-card p-4"
      >
        <div className="min-w-48 flex-1 text-sm">
          <h2 id="startup-question" className="font-medium">
            {t("startupAsk")}
          </h2>
          <p className="mt-1 text-muted-foreground">{t("startupHint")}</p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="ghost"
            disabled={answer.isPending}
            onClick={() => answer.mutate(false)}
          >
            {t("startupNo")}
          </Button>
          <Button
            variant="secondary"
            disabled={answer.isPending}
            onClick={() => answer.mutate(true)}
          >
            {t("startupYes")}
          </Button>
        </div>
      </section>
    </Appear>
  )
}
