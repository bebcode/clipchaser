import { useMutation } from "@tanstack/react-query"
import {
  BadgeCheck,
  Copyright,
  Download,
  Heart,
  Laugh,
  Meh,
  Mic,
  Scissors,
  SlidersHorizontal,
  TriangleAlert,
  X,
} from "lucide-react"
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react"
import { toast } from "sonner"
import { Link, useLocation } from "wouter"

import { toastError } from "@/components/error-note"
import { ClipPlayer } from "@/components/clip-player"
import { TaskStatus } from "@/components/task-status"
import { Appear } from "@/components/ui/appear"
import { Button, buttonVariants } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  active,
  api,
  get,
  queryClient,
  type Clip,
  type ClipDetail,
  type Profile,
  type Reason,
  type StreamDetail,
  type Task,
} from "@/lib/api"
import { clock } from "@/lib/format"
import { describe } from "@/lib/errors"
import { t } from "@/lib/i18n"
import { problemTexts } from "@/lib/problems"
import { maybeRights } from "@/lib/rights"
import { cn } from "@/lib/utils"

let asVideo = true // stays as chosen from one stream to the next

/** The job of a clip worth showing: running, or the newest one if it failed. */
function shownTask(clip: Clip, tasks: Task[]) {
  const mine = tasks.filter((x) => x.clip_id === clip.id)
  const newest = mine.at(-1)
  return (
    mine.findLast(active) ?? (newest?.state === "failed" ? newest : undefined)
  )
}

type Mark = Pick<Clip, "id" | "state" | "reason">

const REASONS = { dull: Meh, rights: Copyright, cut: Scissors }
const WHY = "why" // one question at a time

/** Asked after the clip has gone, so nobody has to answer. */
function askWhy(id: string, tell: (reason: Reason) => void) {
  toast(t("whyRejected"), {
    id: WHY,
    duration: 7000,
    position: "top-center", // at the bottom it would cover the buttons for the next clip
    description: (
      <span className="mt-2 flex flex-wrap gap-1.5" data-clip={id}>
        {(Object.keys(REASONS) as Reason[]).map((reason) => {
          const Icon = REASONS[reason]
          return (
            <Button
              key={reason}
              size="sm"
              variant="secondary"
              onClick={() => {
                toast.dismiss(WHY)
                tell(reason)
              }}
            >
              <Icon /> {t(`reason_${reason}`)}
            </Button>
          )
        })}
      </span>
    ),
  })
}

function useMark(stream: string) {
  const key = [`/streams/${stream}`]
  return useMutation({
    mutationFn: ({ id, state, reason }: Mark) =>
      api<Clip>(`/clips/${id}`, { method: "PATCH", json: { state, reason } }),
    onMutate: ({ id, state, reason = null }) => {
      // the click must feel instant; the engine's own event confirms it
      queryClient.setQueryData<StreamDetail>(
        key,
        (s) =>
          s && {
            ...s,
            items: s.items.map((c) =>
              c.id === id ? { ...c, state, reason } : c
            ),
          }
      )
    },
    onError: (e) => {
      toastError(e)
      queryClient.invalidateQueries({ queryKey: key })
    },
  })
}

function Reasons({
  clip,
  rights,
}: {
  clip: Clip
  rights: ReturnType<typeof maybeRights>
}) {
  const problems = problemTexts(clip)
  return (
    <>
      {problems.length > 0 && (
        <span className="mr-2 text-foreground" title={problems.join("\n")}>
          <TriangleAlert
            aria-hidden
            className="mr-1 inline size-3.5 align-[-2px]"
          />
          {problems.join(" · ")}
        </span>
      )}
      {clip.auto && clip.state === "kept" && (
        <span className="mr-2 text-foreground">
          <BadgeCheck
            aria-hidden
            className="mr-1 inline size-3.5 align-[-2px]"
          />
          {t("autoKept")}
        </span>
      )}
      {rights && (
        <span className="mr-2 text-foreground" title={t(`rights_${rights}`)}>
          <Copyright
            aria-hidden
            className="mr-1 inline size-3.5 align-[-2px]"
          />
          {t("maybeRights")}
        </span>
      )}
      {clip.heard && (
        <Mic
          role="img"
          aria-label={t("heard")}
          className="mr-2 inline size-3.5 align-[-2px] text-foreground"
        />
      )}
      {(clip.laughter ?? 0) >= 0.2 && (
        <span
          className="mr-2 text-foreground"
          title={t("laughing", { n: Math.round(clip.laughter! * 100) })}
        >
          <Laugh
            role="img"
            aria-label={t("laughed")}
            className="mr-1 inline size-3.5 align-[-2px]"
          />
          {t("percent", { n: Math.round(clip.laughter! * 100) })}
        </span>
      )}
      {clip.chat.join("  ")}
    </>
  )
}

function Hotkey({ children }: { children: ReactNode }) {
  return (
    <kbd
      aria-hidden
      className="ml-1 font-sans text-xs opacity-60 pointer-coarse:hidden"
    >
      {children}
    </kbd>
  )
}

/** One big player and the moments beside it. A decision moves on to the next undecided moment. */
export function ClipReview({
  all,
  clips,
  tasks,
  current,
  started,
  tabs,
  onPick,
}: {
  all: Clip[]
  /** the ones in the open tab */
  clips: Clip[]
  tasks: Task[]
  current: Clip
  /** the user has chosen a clip, so sound is no surprise */
  started: boolean
  tabs: ReactNode
  onPick: (clip: Clip) => void
}) {
  const [, go] = useLocation()
  const [finished, setFinished] = useState(asVideo)
  const mark = useMark(current.stream_id)
  const list = useRef<HTMLUListElement>(null)
  const status = shownTask(current, tasks)
  const edit = `/klip/${current.id}`

  const decide = useCallback(
    (state: "kept" | "rejected") => {
      const undo = current.state === state
      mark.mutate({ id: current.id, state: undo ? "new" : state })
      if (undo || state === "kept") toast.dismiss(WHY)
      else
        askWhy(current.id, (reason) =>
          mark.mutate({ id: current.id, state, reason })
        )
      if (undo) return
      const at = clips.findIndex((c) => c.id === current.id)
      const next = [...clips.slice(at + 1), ...clips.slice(0, at)].find(
        (c) => c.state === "new"
      )
      if (next) onPick(next)
    },
    [clips, current, mark, onPick]
  )

  useEffect(() => {
    if (!current.ready) return
    // so the editor is there at once, and the player can grow into it
    void queryClient.prefetchQuery(get<ClipDetail>(`/clips/${current.id}`))
    void queryClient.prefetchQuery(get<Profile>("/profile"))
  }, [current.id, current.ready])

  useEffect(() => {
    const row = list.current?.querySelector('[aria-current="true"]')
    const box = list.current
    if (!row || !box || box.scrollHeight <= box.clientHeight) return
    // only the list moves, never the page
    const a = row.getBoundingClientRect()
    const b = box.getBoundingClientRect()
    if (a.top < b.top) box.scrollBy({ top: a.top - b.top })
    else if (a.bottom > b.bottom) box.scrollBy({ top: a.bottom - b.bottom })
  }, [current.id])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement
      if (
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        el.closest("input, textarea, [role=dialog], [role=alertdialog]")
      )
        return
      const at = clips.findIndex((c) => c.id === current.id)
      const press = e.key.toLowerCase()
      if (press === "arrowdown" || press === "arrowup") {
        const next = clips[at + (press === "arrowdown" ? 1 : -1)]
        if (next) onPick(next)
      } else if (press === "k" && !e.repeat) decide("kept")
      else if (press === "x" && !e.repeat) decide("rejected")
      else if (press === "e" && current.ready) go(edit)
      else if (press === " " && !el.closest("button, a, [role]"))
        document.querySelector<HTMLElement>("[data-play]")?.click()
      else return
      e.preventDefault()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [clips, current, decide, edit, go, onPick])

  return (
    <div className="grid grid-cols-1 gap-x-6 gap-y-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
      <section className="min-w-0">
        <div
          className={cn(
            "overflow-hidden rounded-xl bg-card stage-morph",
            finished
              ? "h-[max(26rem,calc(100svh-23rem))] max-lg:h-[62svh]"
              : "aspect-video"
          )}
        >
          {current.ready ? (
            <ClipPlayer
              key={current.id}
              clip={current}
              autoPlay={started}
              finished={finished}
              onFinished={(value) => {
                asVideo = value
                setFinished(value)
              }}
              canCaption={
                !current.transcribed &&
                !tasks.some(
                  (x) =>
                    x.clip_id === current.id &&
                    x.kind === "transcribe" &&
                    active(x)
                )
              }
            />
          ) : current.emptied && !active(status) ? (
            <div className="grid size-full place-content-center justify-items-center gap-3 p-4 text-center text-sm">
              <p className="text-muted-foreground">{t("emptied")}</p>
              <Button
                variant="secondary"
                onClick={() =>
                  api(`/clips/${current.id}/fetch`, { method: "POST" }).catch(
                    (e) => toastError(e)
                  )
                }
              >
                <Download /> {t("fetchAgain")}
              </Button>
            </div>
          ) : (
            <Skeleton className="size-full rounded-none" />
          )}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-3">
          <div className="min-w-48 flex-1">
            <h2 className="truncate text-lg font-semibold tabular-nums">
              {current.title || clock(current.start)}
            </h2>
            <p className="line-clamp-2 text-sm text-muted-foreground tabular-nums">
              <Reasons clip={current} rights={maybeRights(current, all)} />
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {current.output && (
              <a
                href={`/api/clips/${current.id}/output?download=1`}
                className={buttonVariants({
                  variant: "ghost",
                  size: "icon-lg",
                })}
                aria-label={t("download")}
                title={t("download")}
              >
                <Download />
              </a>
            )}
            {current.ready && (
              <Link
                href={edit}
                className={cn(
                  buttonVariants({ variant: "ghost", size: "lg" }),
                  "max-sm:w-11 max-sm:px-0"
                )}
                title={t("edit")}
              >
                <SlidersHorizontal />{" "}
                <span className="max-sm:sr-only">{t("edit")}</span>{" "}
                <Hotkey>E</Hotkey>
              </Link>
            )}
            <Button
              size="lg"
              variant="secondary"
              aria-pressed={current.state === "rejected"}
              onClick={() => decide("rejected")}
            >
              <X /> {t(current.state === "rejected" ? "rejected" : "reject")}{" "}
              <Hotkey>X</Hotkey>
            </Button>
            <Button
              size="lg"
              variant={current.state === "kept" ? "secondary" : "default"}
              aria-pressed={current.state === "kept"}
              onClick={() => decide("kept")}
            >
              <Heart
                className={cn(
                  current.state === "kept" && "fill-current text-primary"
                )}
              />{" "}
              {t(current.state === "kept" ? "kept" : "keep")} <Hotkey>K</Hotkey>
            </Button>
          </div>
        </div>
        <Appear show={!!status}>
          {status && (
            <TaskStatus
              className="pt-3"
              task={status}
              onRetry={() =>
                api(`/clips/${current.id}/${status.kind}`, { method: "POST" })
              }
            />
          )}
        </Appear>
      </section>

      <section className="flex min-h-0 flex-col lg:relative">
        <div className="flex min-h-0 flex-col gap-3 lg:absolute lg:inset-0">
          {tabs}
          <ul
            ref={list}
            aria-label={t("hypeTable")}
            className="-mx-2 min-h-0 flex-1 scroll-smooth lg:overflow-y-auto"
          >
            {all.map((clip) => (
              <Appear key={clip.id} as="li" show={clips.includes(clip)}>
                <Moment
                  clip={clip}
                  task={shownTask(clip, tasks)}
                  rights={maybeRights(clip, all)}
                  current={clip.id === current.id}
                  onPick={() => onPick(clip)}
                />
              </Appear>
            ))}
          </ul>
        </div>
      </section>
    </div>
  )
}

function Moment({
  clip,
  task,
  rights,
  current,
  onPick,
}: {
  clip: Clip
  task?: Task
  rights: ReturnType<typeof maybeRights>
  current: boolean
  onPick: () => void
}) {
  return (
    <button
      type="button"
      aria-current={current}
      onClick={onPick}
      className={cn(
        "flex w-full items-center gap-3 rounded-lg p-2 text-left transition-colors duration-150 outline-none hover:bg-card focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset",
        current && "bg-accent hover:bg-accent"
      )}
    >
      <span
        className={cn(
          "relative aspect-video w-24 shrink-0 overflow-hidden rounded-md bg-muted transition-opacity",
          clip.state === "rejected" && "opacity-40"
        )}
      >
        {clip.ready ? (
          <img
            src={`/api/clips/${clip.id}/poster`}
            alt=""
            className="size-full object-cover"
            loading="lazy"
          />
        ) : (
          !clip.emptied && <Skeleton className="size-full rounded-none" />
        )}
        <span className="absolute right-1 bottom-1 rounded-sm bg-black/75 px-1 text-xs text-white tabular-nums">
          {clock(clip.edit.end - clip.edit.start)}
        </span>
      </span>
      <span className="min-w-0 flex-1">
        <span
          className={cn(
            "block truncate text-sm font-medium tabular-nums",
            clip.state === "rejected" && "text-muted-foreground"
          )}
        >
          {clip.title || clock(clip.start)}
          {(clip.version ?? 1) > 1 && (
            <span className="ml-2 font-normal text-muted-foreground">
              {t("version", { n: clip.version! })}
            </span>
          )}
        </span>
        <span className="block truncate text-xs text-muted-foreground tabular-nums">
          {task && active(task) ? (
            t("percent", { n: Math.round(task.progress * 100) })
          ) : clip.state === "rejected" && clip.reason ? (
            t(`reason_${clip.reason}`)
          ) : task ? (
            <span className="text-destructive">
              {describe(task.error).code} · {describe(task.error).text}
            </span>
          ) : (
            <Reasons clip={clip} rights={rights} />
          )}
        </span>
      </span>
      {clip.state === "kept" && (
        <Heart
          className="size-4 shrink-0 animate-in fill-current text-primary duration-200 zoom-in-50"
          aria-label={t("kept")}
        />
      )}
      {clip.state === "rejected" && (
        <X
          className="size-4 shrink-0 text-muted-foreground"
          aria-label={t("rejected")}
        />
      )}
    </button>
  )
}
