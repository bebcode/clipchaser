import { useMutation, useQuery } from "@tanstack/react-query"
import { LoaderCircle } from "lucide-react"
import { toast } from "sonner"

import { toastError } from "@/components/error-note"
import { Choice } from "@/components/choice"
import { InstallButton, LookButton, useVersion } from "@/components/new-version"
import { ReportButton } from "@/components/report"
import { Card, Row, SwitchRow } from "@/components/row"
import { useStartup } from "@/components/startup"
import { Button } from "@/components/ui/button"
import { api, get, saveProfile, type Health, type Profile } from "@/lib/api"
import { setLocale, t, useLocale, type Locale } from "@/lib/i18n"

const LANGUAGES: Record<Locale, string> = { tr: "Türkçe", en: "English" }

export function AppSettings() {
  const locale = useLocale()
  const { data } = useQuery(get<Health>("/health"))
  const { data: profile } = useQuery(get<Profile>("/profile"))
  const { data: version } = useVersion()
  const notify = useMutation({
    mutationFn: (on: boolean) =>
      saveProfile(() => ({ notify: on ? locale : "" })),
    onError: toastError,
  })
  const autoUpdate = useMutation({
    mutationFn: (on: boolean) => saveProfile(() => ({ auto_update: on })),
    onError: toastError,
  })
  const startup = useStartup()
  const update = useMutation({
    mutationFn: () => api("/update", { method: "POST" }),
    onSuccess: () => toast.success(t("updated")),
    onError: toastError,
  })
  return (
    <>
      <Card>
        <Row label={t("panelLanguage")} id="panel">
          <Choice
            id="panel"
            value={locale}
            options={LANGUAGES}
            onChange={setLocale}
          />
        </Row>
        {data?.can_notify && profile && (
          <SwitchRow
            id="notify"
            label={t("notify")}
            hint={t("notifyHint")}
            checked={!!profile.notify}
            disabled={notify.isPending}
            onChange={(on) => notify.mutate(on)}
          />
        )}
        {data?.can_start && (
          <SwitchRow
            id="startup"
            label={t("startup")}
            hint={t("startupHint")}
            checked={data.starts}
            disabled={startup.isPending}
            onChange={(on) => startup.mutate(on)}
          />
        )}
      </Card>
      <Card>
        {version && (
          <Row
            label={t("programVersion")}
            hint={
              version.newest
                ? version.progress !== null && !version.wanted
                  ? `${version.current} · ${t("fetching", { v: version.newest })}`
                  : version.current
                : `${version.current} · ${t("newest")}`
            }
          >
            {version.newest ? (
              <InstallButton version={version} />
            ) : (
              !version.store && <LookButton />
            )}
          </Row>
        )}
        {version?.own && profile && (
          <SwitchRow
            id="auto-update"
            label={t("autoUpdate")}
            hint={t("autoUpdateHint")}
            checked={profile.auto_update}
            disabled={autoUpdate.isPending}
            onChange={(on) => autoUpdate.mutate(on)}
          />
        )}
        {version && !version.store && (
          <Row label={t("downloader")} hint={t("downloaderHint")}>
            <Button
              variant="secondary"
              title={data?.ytdlp}
              disabled={update.isPending}
              onClick={() => update.mutate()}
            >
              {update.isPending && <LoaderCircle className="animate-spin" />}
              {t("update")}
            </Button>
          </Row>
        )}
        <Row label={t("problem")} hint={t("problemHint")}>
          <ReportButton />
        </Row>
      </Card>
    </>
  )
}
