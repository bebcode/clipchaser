import { useMutation, useQuery } from "@tanstack/react-query"
import { Clapperboard, Download, Trash2 } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { useLocation } from "wouter"

import { ClipReview } from "@/components/clip-review"
import { HypeGraph } from "@/components/hype-graph"
import { TaskStatus } from "@/components/task-status"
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
import { Appear } from "@/components/ui/appear"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  active,
  api,
  get,
  queryClient,
  type Clip,
  type StreamDetail,
} from "@/lib/api"
import { clock, day } from "@/lib/format"
import { errorText, t, useLocale } from "@/lib/i18n"

type Filter = "all" | Clip["state"]

/** The clip each stream was left at, to come back to from the editor. */
const leftAt = new Map<string, string>()

export function StreamPage({ id }: { id: string }) {
  const locale = useLocale()
  const [, go] = useLocation()
  const [filter, setFilter] = useState<Filter>("all")
  const [picked, setPicked] = useState(leftAt.get(id))
  const [started, setStarted] = useState(false)
  const key = `/streams/${id}`
  const { data: stream, error } = useQuery(get<StreamDetail>(key))

  const pick = (clip: Clip) => {
    leftAt.set(id, clip.id)
    setPicked(clip.id)
    setStarted(true)
  }

  const add = useMutation({
    mutationFn: (at: number) => {
      const start = Math.max(0, Math.round(at) - 20)
      return api<Clip>(`${key}/clips`, {
        method: "POST",
        json: { start, end: Math.min(stream!.duration, start + 40) },
      })
    },
    onSuccess: (clip) => {
      setFilter("all")
      pick(clip)
      toast.success(t("added", { t: clock(clip.start) }))
    },
    onError: (e) => toast.error(errorText(e)),
  })
  const renderKept = useMutation({
    mutationFn: () => api(`${key}/render`, { method: "POST" }),
    onError: (e) => toast.error(errorText(e)),
  })
  const remove = useMutation({
    mutationFn: () => api(key, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: [key] })
      queryClient.invalidateQueries({ queryKey: ["/streams"] })
      go("/")
    },
    onError: (e) => toast.error(errorText(e)),
  })

  if (error)
    return (
      <p className="mx-auto max-w-6xl px-4 py-16 text-destructive">
        {errorText(error)}
      </p>
    )
  if (!stream)
    return (
      <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-8">
        <Skeleton className="h-14 w-80 max-w-full" />
        <Skeleton className="h-24 rounded-xl" />
        <Skeleton className="aspect-video rounded-xl lg:w-2/3" />
      </div>
    )

  const count = (state: Clip["state"]) =>
    stream.items.filter((c) => c.state === state).length
  const items = stream.items.filter(
    (c) => filter === "all" || c.state === filter
  )
  // a decided clip may have left the open tab, but stays in the player
  const current =
    stream.items.find((c) => c.id === picked) ??
    stream.items.find((c) => c.state === "new") ??
    stream.items[0]
  // clips keep arriving during a scan: the one being watched must not make way for an earlier one
  if (!picked && current) setPicked(current.id)
  const rendering = new Set(
    stream.tasks
      .filter((x) => x.kind === "render" && active(x))
      .map((x) => x.clip_id)
  )
  const toRender = stream.items.filter(
    (c) =>
      c.state === "kept" &&
      c.ready &&
      !rendering.has(c.id) &&
      c.output?.revision !== c.revision
  )
  const finished = stream.items.filter((c) => c.state === "kept" && c.output)
  const scanning = active(stream.scan)
  const facts = [
    stream.platform === "file" && !stream.sample
      ? t("fileSource")
      : stream.channel,
    day(stream.started || stream.created, locale),
    stream.duration ? clock(stream.duration) : "",
  ].filter(Boolean)

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8">
      <header className="flex flex-wrap items-start gap-2">
        <div className="mr-2 min-w-48 flex-1">
          <h1 className="text-2xl font-semibold tracking-tight text-balance break-words">
            {stream.title ||
              (stream.scan?.state === "failed" ? stream.url : t("untitled"))}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground tabular-nums">
            {facts.join(" · ")}
          </p>
        </div>
        {toRender.length > 0 && (
          <Button
            // everything is decided: this is the next step
            variant={count("new") || scanning ? "secondary" : "default"}
            className="rise"
            disabled={renderKept.isPending}
            onClick={() => renderKept.mutate()}
          >
            <Clapperboard /> {t("renderKept", { n: toRender.length })}
          </Button>
        )}
        {finished.length > 1 && (
          <Button
            className="rise"
            variant="secondary"
            onClick={() => downloadAll(finished)}
          >
            <Download /> {t("downloadReady", { n: finished.length })}
          </Button>
        )}
        <AlertDialog>
          <AlertDialogTrigger
            render={
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("remove")}
                title={t("remove")}
              />
            }
          >
            <Trash2 />
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>{t("removeTitle")}</AlertDialogTitle>
              <AlertDialogDescription>{t("removeText")}</AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>{t("cancel")}</AlertDialogCancel>
              <AlertDialogAction
                variant="destructive"
                disabled={remove.isPending}
                onClick={() => remove.mutate()}
              >
                {t("remove")}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </header>

      <Appear show={!!stream.scan && stream.scan.state !== "done"}>
        {stream.scan && (
          <TaskStatus
            className="pt-6"
            task={stream.scan}
            onRetry={() => api(`${key}/scan`, { method: "POST" })}
          />
        )}
      </Appear>

      <div className="mt-6">
        {stream.hype.length ? (
          <HypeGraph
            values={stream.hype}
            duration={stream.duration}
            clips={stream.items}
            label={t(
              stream.platform === "file" && !stream.sample
                ? "loudLabel"
                : "hypeLabel"
            )}
            current={current}
            scanning={scanning && stream.scan?.message === "chat"}
            onAdd={(at) => add.mutate(at)}
            onPick={(clip) => {
              setFilter("all")
              pick(clip)
            }}
          />
        ) : (
          scanning && (
            <p className="rounded-xl bg-card px-4 py-13.5 text-center text-sm text-muted-foreground">
              {t("hypeWaiting")}
            </p>
          )
        )}
      </div>

      {current ? (
        <div className="mt-6 rise">
          <ClipReview
            all={stream.items}
            clips={items}
            tasks={stream.tasks}
            current={current}
            started={started}
            onPick={pick}
            tabs={
              <Tabs
                value={filter}
                onValueChange={(v) => setFilter(v as Filter)}
              >
                <TabsList className="w-full tabular-nums max-sm:*:px-1.5">
                  <TabsTrigger value="all">
                    {t("allMoments")} {stream.items.length}
                  </TabsTrigger>
                  {(
                    [
                      ["new", "tabNew"],
                      ["kept", "tabKept"],
                      ["rejected", "tabRejected"],
                    ] as const
                  ).map(([state, label]) => (
                    <TabsTrigger key={state} value={state}>
                      {t(label)} {count(state)}
                    </TabsTrigger>
                  ))}
                </TabsList>
                <Appear show={items.length === 0}>
                  <p className="pt-1 text-sm text-muted-foreground">
                    {t("emptyTab")}
                  </p>
                </Appear>
              </Tabs>
            }
          />
        </div>
      ) : (
        stream.scan?.state === "done" && (
          <p className="mt-8 text-sm text-muted-foreground">{t("noMoments")}</p>
        )
      )}
    </div>
  )
}

/** Spaced out, because browsers drop downloads that start together. */
async function downloadAll(clips: Clip[]) {
  for (const clip of clips) {
    const link = document.createElement("a")
    link.href = `/api/clips/${clip.id}/output?download=1`
    link.download = ""
    link.click()
    await new Promise((done) => setTimeout(done, 500))
  }
}
