import { useQuery } from "@tanstack/react-query"
import { Plus } from "lucide-react"
import { Link } from "wouter"

import { ErrorNote } from "@/components/error-note"
import { Following } from "@/components/follow"
import { Page, PageHeader } from "@/components/page"
import { SampleButton } from "@/components/sample-button"
import { StartupQuestion } from "@/components/startup"
import { StreamRow } from "@/components/stream-row"
import { buttonVariants } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { get, type Stream } from "@/lib/api"
import { t, useLocale } from "@/lib/i18n"

export function StreamsPage() {
  useLocale()
  const { data, error, isPending } = useQuery(get<Stream[]>("/streams"))
  const add = (
    <Link
      href="/"
      className={buttonVariants({
        variant: data?.length === 0 ? "default" : "secondary",
      })}
    >
      <Plus /> {t("addStream")}
    </Link>
  )
  return (
    <Page>
      <PageHeader title={t("streams")}>
        <Following />
        {!!data?.length && add}
      </PageHeader>
      <StartupQuestion />
      {isPending && (
        <div className="mt-6 space-y-2">
          <Skeleton className="h-21 rounded-xl" />
          <Skeleton className="h-21 rounded-xl" />
          <Skeleton className="h-21 rounded-xl" />
        </div>
      )}
      {error && (
        <p className="mt-6 text-sm text-destructive">
          <ErrorNote error={error} />
        </p>
      )}
      {data?.length === 0 && (
        <div className="mt-6 grid justify-items-center gap-4 rounded-xl bg-card px-4 py-14">
          <p className="text-muted-foreground">{t("emptyStreams")}</p>
          <div className="flex flex-wrap justify-center gap-2">
            <SampleButton />
            {add}
          </div>
        </div>
      )}
      {!!data?.length && (
        <ul className="-mx-3 mt-4">
          {data.map((s) => (
            <li key={s.id}>
              <StreamRow stream={s} />
            </li>
          ))}
        </ul>
      )}
    </Page>
  )
}
