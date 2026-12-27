import { useMutation, useQuery } from "@tanstack/react-query"
import { Check, Download, Trash2, X } from "lucide-react"
import { toast } from "sonner"

import { ErrorNote, toastError } from "@/components/error-note"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { api, get, queryClient, saveProfile, type Model } from "@/lib/api"
import { t, useLocale, type Key } from "@/lib/i18n"

const NAMES: Record<string, string> = {
  small: "Small",
  medium: "Medium",
  "large-v3-turbo": "Large v3 Turbo",
  "large-v3": "Large v3",
}
const refresh = () => queryClient.invalidateQueries({ queryKey: ["/models"] })

/** Download, choose and delete the models that turn speech into words. */
export function SpeechModels({ chosen }: { chosen: string }) {
  const locale = useLocale()
  const { data: models = [] } = useQuery({
    ...get<Model[]>("/models"),
    refetchInterval: (q) =>
      q.state.data?.some((m) => m.progress !== null) ? 1000 : false,
  })
  const act = useMutation({
    mutationFn: ({ id, method }: { id: string; method: "POST" | "DELETE" }) =>
      api(`/models/${id}`, { method }),
    onSettled: refresh,
    onError: toastError,
  })
  const use = useMutation({
    mutationFn: (model: string) => saveProfile(() => ({ model })),
    onSuccess: () => toast.success(t("modelChosen")),
    onError: toastError,
  })
  return (
    <ul className="w-full space-y-2">
      {models.map((m) => {
        const active = m.id === chosen
        const size = `${(m.size / 1e9).toLocaleString(locale, { maximumFractionDigits: 1 })} GB`
        return (
          <li
            key={m.id}
            className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl bg-secondary/60 px-3 py-2.5"
          >
            <div className="min-w-40 flex-1">
              <p className="font-medium">
                {NAMES[m.id]}{" "}
                <span className="font-normal text-muted-foreground tabular-nums">
                  {size}
                </span>
              </p>
              <p className="text-sm text-muted-foreground">
                {t(`model_${m.id}` as Key)}
              </p>
              {m.failed && (
                <p className="text-sm text-destructive">
                  <ErrorNote error="model_failed" />
                </p>
              )}
            </div>
            {m.progress !== null ? (
              <>
                <progress
                  className="h-1.5 w-24 overflow-hidden rounded-full accent-foreground"
                  aria-label={t("modelDownloading")}
                  value={m.progress}
                />
                <span className="w-10 text-right text-sm tabular-nums">
                  {t("percent", { n: Math.floor(m.progress * 100) })}
                </span>
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  aria-label={t("stop")}
                  title={t("stop")}
                  onClick={() => act.mutate({ id: m.id, method: "DELETE" })}
                >
                  <X />
                </Button>
              </>
            ) : active ? (
              <>
                {!m.here && (
                  <Button
                    type="button"
                    variant="secondary"
                    disabled={act.isPending}
                    onClick={() => act.mutate({ id: m.id, method: "POST" })}
                  >
                    <Download /> {t("download")}
                  </Button>
                )}
                <span className="flex h-9 items-center gap-1.5 px-2 text-sm">
                  <Check className="size-4" /> {t("modelActive")}
                </span>
              </>
            ) : m.here ? (
              <>
                <Button
                  type="button"
                  variant="secondary"
                  disabled={use.isPending}
                  onClick={() => use.mutate(m.id)}
                >
                  {t("modelUse")}
                </Button>
                <AlertDialog>
                  <AlertDialogTrigger
                    render={
                      <Button
                        type="button"
                        size="icon"
                        variant="ghost"
                        aria-label={t("remove")}
                        title={t("remove")}
                      />
                    }
                  >
                    <Trash2 />
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>
                        {t("modelRemoveTitle", { name: NAMES[m.id] })}
                      </AlertDialogTitle>
                      <AlertDialogDescription>
                        {t("modelRemoveText", { size })}
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>{t("cancel")}</AlertDialogCancel>
                      <AlertDialogAction
                        variant="destructive"
                        onClick={() =>
                          act.mutate({ id: m.id, method: "DELETE" })
                        }
                      >
                        {t("remove")}
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </>
            ) : (
              <Button
                type="button"
                variant="secondary"
                disabled={act.isPending}
                onClick={() => act.mutate({ id: m.id, method: "POST" })}
              >
                <Download /> {t("download")}
              </Button>
            )}
          </li>
        )
      })}
    </ul>
  )
}
