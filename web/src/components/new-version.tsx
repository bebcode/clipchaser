import { useMutation, useQuery } from "@tanstack/react-query"
import { LoaderCircle } from "lucide-react"
import { useEffect } from "react"
import { toast } from "sonner"

import { Appear } from "@/components/ui/appear"
import { Button, buttonVariants } from "@/components/ui/button"
import { api, get, queryClient, type Version } from "@/lib/api"
import { errorText, t } from "@/lib/i18n"

const query = get<Version>("/version")

/** The engine asks GitHub, not the page, and not more often than every few hours. */
export const useVersion = () =>
  useQuery({
    ...query,
    staleTime: 0,
    refetchInterval: ({ state }) =>
      state.data?.progress != null ? 500 : 3600_000,
  })

export function InstallButton({ version }: { version: Version }) {
  const install = useMutation({
    mutationFn: () => api("/version", { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries(query),
    onError: (e) => toast.error(errorText(e)),
  })
  if (!version.newest) return null
  if (!version.one_click)
    return (
      <a
        href={version.page}
        target="_blank"
        rel="noreferrer"
        className={buttonVariants({ size: "sm" })}
      >
        {t("getIt")}
      </a>
    )
  const { progress } = version
  return (
    <Button
      size="sm"
      disabled={install.isPending || progress !== null}
      onClick={() => install.mutate()}
    >
      {progress !== null && <LoaderCircle className="animate-spin" />}
      {progress === null
        ? t("install")
        : t("installing", {
            p: t("percent", { n: Math.round(progress * 100) }),
          })}
    </Button>
  )
}

/** For the settings: asks now, whatever was asked before. */
export function LookButton() {
  const look = useMutation({
    mutationFn: () => api<Version>("/version/look", { method: "POST" }),
    onSuccess: (now) => {
      queryClient.setQueryData(query.queryKey, now)
      if (!now.newest) toast.success(t("newest"))
    },
    onError: (e) => toast.error(errorText(e)),
  })
  return (
    <Button
      variant="secondary"
      disabled={look.isPending}
      onClick={() => look.mutate()}
    >
      {look.isPending && <LoaderCircle className="animate-spin" />}
      {t("lookNew")}
    </Button>
  )
}

/** Above every page but the editor, for as long as a newer version is out. */
export function NewVersion() {
  const { data } = useVersion()
  const failed = data?.failed
  useEffect(() => {
    if (failed) toast.error(t("err_update_failed"))
  }, [failed])
  return (
    <Appear show={!!data?.newest}>
      {data?.newest && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 bg-card px-4 py-2 text-sm"
        >
          <span>{t("newVersion", { v: data.newest })}</span>
          {data.progress === null ? (
            <a
              href={data.page}
              target="_blank"
              rel="noreferrer"
              className="text-muted-foreground underline underline-offset-4 hover:text-foreground"
            >
              {t("whatsNew")}
            </a>
          ) : (
            <span className="text-muted-foreground">{t("reopens")}</span>
          )}
          <InstallButton version={data} />
        </div>
      )}
    </Appear>
  )
}
