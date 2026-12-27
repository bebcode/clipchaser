import { ErrorNote, toastError } from "@/components/error-note"
import { useMutation, useQuery } from "@tanstack/react-query"
import { Check, Clapperboard, Download, Play } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { Link } from "wouter"

import { Page, PageHeader } from "@/components/page"
import { Appear } from "@/components/ui/appear"
import { Button, buttonVariants } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { VideoDialog } from "@/components/video-dialog"
import { api, get, queryClient, type Video } from "@/lib/api"
import { clock } from "@/lib/format"
import { t, useLocale } from "@/lib/i18n"
import { cn } from "@/lib/utils"

const query = get<Video[]>("/videos")

/** The finished videos of every stream: what is left to share, and what is done. */
export function VideosPage() {
  useLocale()
  const { data, error, isPending } = useQuery(query)
  const [done, setDone] = useState(false)
  const [open, setOpen] = useState<string | null>(null)
  const mark = useMutation({
    mutationFn: ({ id, shared }: { id: string; shared: boolean }) =>
      api(`/clips/${id}`, { method: "PATCH", json: { shared } }),
    onMutate: ({ id, shared }) =>
      queryClient.setQueryData<Video[]>(query.queryKey, (list) =>
        list?.map((v) =>
          v.id === id
            ? { ...v, shared_at: shared ? Date.now() / 1000 : null }
            : v
        )
      ),
    onError: (e) => {
      toastError(e)
      queryClient.invalidateQueries({ queryKey: query.queryKey })
    },
  })
  const saveAll = useMutation({
    mutationFn: () =>
      api<{ folder: string; saved: number }>("/videos/save", {
        method: "POST",
      }),
    onSuccess: ({ folder, saved }) =>
      toast.success(t("savedAll", { n: saved }), { description: folder }),
    onError: (e) => toastError(e),
  })
  const count = (shared: boolean) =>
    data?.filter((v) => !!v.shared_at === shared).length ?? 0
  const shown = data?.filter((v) => !!v.shared_at === done) ?? []
  const current = data?.find((v) => v.id === open)
  return (
    <Page width="wide">
      <PageHeader title={t("videos")}>
        {!done && count(false) > 1 && (
          <Button
            variant="ghost"
            className="h-10"
            disabled={saveAll.isPending}
            onClick={() => saveAll.mutate()}
          >
            <Download /> {t("downloadReady", { n: count(false) })}
          </Button>
        )}
        {!!data?.length && (
          <Tabs value={done} onValueChange={(v) => setDone(v as boolean)}>
            <TabsList className="tabular-nums">
              <TabsTrigger value={false}>
                {t("toShare")} {count(false)}
              </TabsTrigger>
              <TabsTrigger value={true}>
                {t("shared")} {count(true)}
              </TabsTrigger>
            </TabsList>
          </Tabs>
        )}
      </PageHeader>
      {error && (
        <p className="mt-6 text-sm text-destructive">
          <ErrorNote error={error} />
        </p>
      )}
      {isPending && (
        <div className={GRID}>
          {[0, 1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="aspect-[9/16] rounded-xl" />
          ))}
        </div>
      )}
      {data?.length === 0 && (
        <div className="mt-6 grid justify-items-center gap-4 rounded-xl bg-card px-4 py-14">
          <p className="text-muted-foreground">{t("noReadyVideos")}</p>
          <Link href="/yayinlar" className={buttonVariants()}>
            <Clapperboard /> {t("toStreams")}
          </Link>
        </div>
      )}
      <Appear show={!!data?.length && !shown.length}>
        <p className="mt-6 rounded-xl bg-card px-4 py-14 text-center text-muted-foreground">
          {t(done ? "noneShared" : "allShared")}
        </p>
      </Appear>
      <ul className={GRID}>
        {shown.map((v) => (
          <VideoCard
            key={v.id}
            video={v}
            onOpen={() => setOpen(v.id)}
            onMark={(shared) => mark.mutate({ id: v.id, shared })}
          />
        ))}
      </ul>
      <VideoDialog
        video={current}
        onClose={() => setOpen(null)}
        onMark={(shared) => current && mark.mutate({ id: current.id, shared })}
      />
    </Page>
  )
}

const GRID =
  "mt-6 grid grid-cols-[repeat(auto-fill,minmax(min(10.5rem,45%),1fr))] gap-x-4 gap-y-6"

function VideoCard({
  video: v,
  onOpen,
  onMark,
}: {
  video: Video
  onOpen: () => void
  onMark: (shared: boolean) => void
}) {
  const name = v.title || clock(v.start)
  const stale = v.output.revision !== v.revision
  return (
    <li className="min-w-0 rise">
      <button
        type="button"
        aria-label={name}
        onClick={onOpen}
        className="group relative block aspect-[9/16] w-full overflow-hidden rounded-xl bg-card outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <img
          src={
            v.cover_at
              ? `/api/clips/${v.id}/cover?last=1&v=${v.cover_at}`
              : `/api/clips/${v.id}/poster`
          }
          alt=""
          loading="lazy"
          className="size-full object-cover transition-[scale] duration-250 ease-(--ease) group-hover:scale-103"
        />
        <span
          aria-hidden
          className="absolute inset-0 m-auto grid size-12 place-items-center rounded-full bg-black/60 text-white opacity-0 transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
        >
          <Play className="size-5 translate-x-0.5 fill-current" />
        </span>
        <span className="absolute right-2 bottom-2 rounded-sm bg-black/75 px-1 text-xs text-white tabular-nums">
          {clock(v.output.duration)}
        </span>
        {stale && (
          <span
            title={t("outdated")}
            className="absolute top-2 left-2 rounded-sm bg-black/75 px-1.5 py-0.5 text-xs text-white"
          >
            {t("stale")}
          </span>
        )}
      </button>
      <p className="mt-2 truncate text-sm font-medium" title={name}>
        {name}
      </p>
      <p className="truncate text-xs text-muted-foreground" title={v.stream}>
        {v.stream}
      </p>
      <div className="mt-2 flex items-center gap-1">
        <Button
          size="sm"
          variant="secondary"
          className="min-w-0 flex-1"
          aria-pressed={!!v.shared_at}
          onClick={() => onMark(!v.shared_at)}
        >
          <Check className={cn(v.shared_at && "text-primary")} />
          {t(v.shared_at ? "sharedOn" : "markShared")}
        </Button>
        <a
          href={`/api/clips/${v.id}/output?download=1`}
          className={buttonVariants({ variant: "ghost", size: "icon-sm" })}
          aria-label={`${t("download")}: ${name}`}
          title={t("download")}
        >
          <Download />
        </a>
      </div>
    </li>
  )
}
