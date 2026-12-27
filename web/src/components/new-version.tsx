import { useMutation, useQuery } from "@tanstack/react-query"
import { LoaderCircle } from "lucide-react"
import { useEffect, useState } from "react"
import { toast } from "sonner"

import { ErrorNote, toastError } from "@/components/error-note"
import { Appear } from "@/components/ui/appear"
import { Button, buttonVariants } from "@/components/ui/button"
import { api, get, queryClient, type Profile, type Version } from "@/lib/api"
import { t } from "@/lib/i18n"

const query = get<Version>("/version")
const bar =
  "flex flex-wrap items-center justify-center gap-x-4 gap-y-2 bg-card px-4 py-2 text-sm"

/** The engine asks GitHub, not the page, and not more often than every few hours. */
export const useVersion = () =>
  useQuery({
    ...query,
    staleTime: 0,
    refetchInterval: ({ state }) =>
      state.data?.progress != null || state.data?.fixing ? 500 : 60_000,
  })

export function InstallButton({ version }: { version: Version }) {
  const install = useMutation({
    mutationFn: () => api("/version", { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries(query),
    onError: toastError,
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
  // what ClipChaser fetches by itself does not keep anyone from asking for it now
  const waits = install.isPending || version.wanted || version.progress === 1
  return (
    <Button size="sm" disabled={waits} onClick={() => install.mutate()}>
      {waits && <LoaderCircle className="animate-spin" />}
      {waits
        ? t("installing", {
            p: t("percent", { n: Math.round((version.progress ?? 0) * 100) }),
          })
        : t(version.ready ? "restartNow" : "install")}
    </Button>
  )
}

/** The files for the NVIDIA card, or whatever else the setup could not install. */
function MissingParts({ version }: { version: Version }) {
  const fix = useMutation({
    mutationFn: () => api("/parts", { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries(query),
    onError: toastError,
  })
  const busy = fix.isPending || version.fixing
  return (
    <div role="status" className={bar}>
      <span>
        <ErrorNote error={version.parts} />
      </span>
      <Button size="sm" disabled={busy} onClick={() => fix.mutate()}>
        {busy && <LoaderCircle className="animate-spin" />}
        {t(busy ? "partsFixing" : "partsMissing")}
      </Button>
    </div>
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
    onError: toastError,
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

/** Above every page but the editor: a newer version that is ready, or that ClipChaser does not get by itself. */
export function NewVersion() {
  const { data } = useVersion()
  const { data: profile } = useQuery(get<Profile>("/profile"))
  const [later, setLater] = useState<string | null>(null)
  const tell = data?.tell
  const page = data?.page
  useEffect(() => {
    if (tell?.updated)
      toast.success(t("updatedTo", { v: tell.updated }), {
        action: { label: t("whatsNew"), onClick: () => window.open(page) },
      })
    if (tell?.fixed) toast.success(t("partsFixed"))
    if (tell?.error) toastError(tell.error)
  }, [tell, page])
  const alone =
    profile?.auto_update && data?.one_click && !data.error && !data.wanted
  const show = !!data?.newest && data.newest !== later && (data.ready || !alone)
  return (
    <>
      <Appear show={!!data?.parts}>
        {data?.parts && <MissingParts version={data} />}
      </Appear>
      <Appear show={show}>
        {data?.newest && (
          <div role="status" className={bar}>
            <span>
              {t(
                data.ready && profile?.auto_update
                  ? "updateReady"
                  : "newVersion",
                { v: data.newest }
              )}
            </span>
            {data.wanted ? (
              <span className="text-muted-foreground">{t("reopens")}</span>
            ) : (
              <a
                href={data.page}
                target="_blank"
                rel="noreferrer"
                className="text-muted-foreground underline underline-offset-4 hover:text-foreground"
              >
                {t("whatsNew")}
              </a>
            )}
            <span className="flex items-center gap-1">
              <InstallButton version={data} />
              {!data.wanted && (
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setLater(data.newest)}
                >
                  {t("notNow")}
                </Button>
              )}
            </span>
          </div>
        )}
      </Appear>
    </>
  )
}
