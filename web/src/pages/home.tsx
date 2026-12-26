import { useMutation, useQuery } from "@tanstack/react-query"
import {
  ArrowRight,
  Bell,
  FileVideo,
  LoaderCircle,
  Play,
  X,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"
import { Link, useLocation } from "wouter"

import { Sparkline } from "@/components/hype-graph"
import { StartupQuestion } from "@/components/startup"
import { Appear } from "@/components/ui/appear"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  active,
  api,
  get,
  queryClient,
  upload,
  type ChannelVideo,
  type Follow,
  type Stream,
  type StreamDetail,
} from "@/lib/api"
import { clock, day, kickMinutes } from "@/lib/format"
import { errorText, t, useLocale, type Key } from "@/lib/i18n"
import { shake } from "@/lib/nudge"
import { cn } from "@/lib/utils"

const CHANNEL =
  /^(https?:\/\/)?((www|m)\.)?(kick\.com|twitch\.tv)\/[\w-]+(\/videos)?\/?([?#].*)?$/i

export function Home() {
  const locale = useLocale()
  const [, go] = useLocation()
  const [link, setLink] = useState("")
  const [missing, setMissing] = useState(false) // pressed without a link
  const [copied, setCopied] = useState<number | null>(null)
  const abort = useRef<AbortController | null>(null)
  const picker = useRef<HTMLInputElement>(null)
  const field = useRef<HTMLInputElement>(null)
  const bar = useRef<HTMLFormElement>(null)
  const streams = useQuery(get<Stream[]>("/streams"))

  const open = (stream: Stream) => {
    queryClient.invalidateQueries({ queryKey: ["/streams"] })
    go(`/yayin/${stream.id}`)
  }
  const add = useMutation({
    mutationFn: (url: string) =>
      api<Stream>("/streams", { method: "POST", json: { url } }),
    onSuccess: open,
  })
  const sample = useMutation({
    mutationFn: () => api<Stream>("/sample", { method: "POST" }),
    onSuccess: open,
  })
  const channel = useMutation({
    mutationFn: (url: string) =>
      api<ChannelVideo[]>(`/channel?url=${encodeURIComponent(url)}`),
  })
  const followed = useQuery(get<Follow>("/follow"))
  const follow = useMutation({
    mutationFn: (url: string | null) =>
      url
        ? api<Follow>("/follow", { method: "PUT", json: { url } })
        : api<Follow>("/follow", { method: "DELETE" }),
    onSuccess: (now) => {
      queryClient.setQueryData(["/follow"], now ?? null)
      if (now) toast.success(t("followOn"))
    },
    onError: (e) => toast.error(errorText(e)),
  })
  const file = useMutation({
    mutationFn: (f: File) => {
      abort.current = new AbortController()
      setCopied(0)
      return upload(f, setCopied, abort.current.signal)
    },
    onSuccess: open,
    onSettled: () => setCopied(null),
  })
  // a video can be dropped anywhere on the page
  const [dropping, setDropping] = useState(false)
  const copy = file.mutate
  const copying = file.isPending
  useEffect(() => {
    const video = (e: DragEvent) => e.dataTransfer?.types.includes("Files")
    const over = (e: DragEvent) => {
      if (!video(e)) return
      e.preventDefault()
      setDropping(!copying)
    }
    const leave = (e: DragEvent) => {
      if (!e.relatedTarget) setDropping(false)
    }
    const drop = (e: DragEvent) => {
      if (!video(e)) return
      e.preventDefault()
      setDropping(false)
      const f = e.dataTransfer?.files[0]
      if (f && !copying) copy(f)
    }
    window.addEventListener("dragover", over)
    window.addEventListener("dragleave", leave)
    window.addEventListener("drop", drop)
    return () => {
      window.removeEventListener("dragover", over)
      window.removeEventListener("dragleave", leave)
      window.removeEventListener("drop", drop)
    }
  }, [copy, copying])
  const submit = (url: string) => {
    add.reset()
    channel.reset()
    if (CHANNEL.test(url)) channel.mutate(url)
    else add.mutate(url)
  }
  const failed =
    add.error ??
    channel.error ??
    sample.error ??
    (file.error?.message === "cancelled" ? null : file.error)
  useEffect(() => {
    if (failed) shake(bar.current)
  }, [failed])
  const busy = add.isPending || channel.isPending

  return (
    <div className="mx-auto w-full max-w-3xl px-4 pt-[clamp(2.5rem,12svh,8rem)] pb-16">
      <h1 className="text-center text-3xl font-semibold tracking-tight text-balance">
        {t("newTitle")}
      </h1>
      <form
        ref={bar}
        className="mt-7 flex items-center gap-1 rounded-2xl border bg-card p-1.5 transition-colors focus-within:border-foreground/35 has-aria-invalid:border-destructive"
        onSubmit={(e) => {
          e.preventDefault()
          if (link.trim()) submit(link.trim())
          else {
            for (const old of [add, channel, sample, file]) old.reset()
            setMissing(true)
            shake(bar.current)
            field.current?.focus()
          }
        }}
      >
        <Button
          type="button"
          variant="ghost"
          size="icon-lg"
          aria-label={t("chooseFile")}
          title={t("chooseFile")}
          disabled={copied !== null}
          onClick={() => picker.current?.click()}
        >
          <FileVideo />
        </Button>
        <input
          ref={field}
          aria-label={t("linkLabel")}
          aria-invalid={missing || !!failed || undefined}
          aria-describedby="link-help"
          className="h-11 min-w-0 flex-1 bg-transparent px-2 text-base outline-none placeholder:text-muted-foreground"
          placeholder="https://kick.com/…"
          autoComplete="off"
          spellCheck={false}
          autoFocus
          value={link}
          onChange={(e) => {
            setLink(e.target.value)
            setMissing(false)
          }}
        />
        <Button
          type="submit"
          size="lg"
          className="max-sm:w-11 max-sm:px-0"
          disabled={busy}
        >
          <span className="max-sm:sr-only">{t("scan")}</span>
          {busy ? <LoaderCircle className="animate-spin" /> : <ArrowRight />}
        </Button>
      </form>
      <p
        id="link-help"
        className="mx-auto mt-4 max-w-xl text-center text-sm text-balance"
      >
        {missing || failed ? (
          <span role="alert" className="block rise text-destructive">
            {failed ? errorText(failed) : t("linkMissing")}
          </span>
        ) : (
          <span className="text-muted-foreground">
            <span className="text-foreground">{t("linkHint")}</span>
            <br />
            {t("linkMore")}
          </span>
        )}
      </p>

      <p className="mt-2 text-center text-xs text-balance text-muted-foreground">
        {t("speedHint", { n: kickMinutes(3600) })}
        <br />
        {t("ownContent")}
      </p>
      <input
        ref={picker}
        type="file"
        accept="video/*,.mkv,.flv,.ts"
        hidden
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) file.mutate(f)
          e.target.value = ""
        }}
      />
      <Appear show={copied !== null}>
        <div className="flex items-center justify-center gap-3 pt-4 text-sm">
          <span className="tabular-nums">
            {t("uploading")}{" "}
            {t("percent", { n: Math.round((copied ?? 0) * 100) })}
          </span>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => abort.current?.abort()}
          >
            {t("cancel")}
          </Button>
        </div>
      </Appear>
      <div
        aria-hidden={!dropping}
        className={cn(
          "pointer-events-none fixed inset-3 z-50 grid place-items-center rounded-2xl border-2 border-dashed border-foreground/50 bg-background/90 text-lg font-medium transition-[opacity,scale] duration-200 ease-(--ease)",
          !dropping && "scale-[0.98] opacity-0"
        )}
      >
        {t("dropVideo")}
      </div>

      <Appear show={!!channel.data}>
        <section className="-mx-3 px-3 pt-10">
          <div className="flex min-h-9 flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <h2 className="text-lg font-semibold">{t("chooseStream")}</h2>
            <Button
              variant="secondary"
              title={t("followHint")}
              disabled={follow.isPending || !channel.variables}
              onClick={() => follow.mutate(channel.variables!)}
            >
              {follow.isPending ? (
                <LoaderCircle className="animate-spin" />
              ) : (
                <Bell />
              )}
              {t("follow")}
            </Button>
          </div>
          {channel.data?.length === 0 && (
            <p className="mt-2 text-sm text-muted-foreground">
              {t("noVideos")}
            </p>
          )}
          <ul className="-mx-3 mt-2">
            {channel.data?.map((v) => (
              <li key={v.url}>
                <button
                  type="button"
                  disabled={add.isPending}
                  onClick={() => add.mutate(v.url)}
                  className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition-colors outline-none hover:bg-card focus-visible:bg-accent"
                >
                  <span className="min-w-0 flex-1 truncate">{v.title}</span>
                  <span className="shrink-0 text-sm text-muted-foreground tabular-nums">
                    {day(v.started, locale)} · {clock(v.duration)}
                    {v.url.includes("kick.com") && (
                      <span className="max-sm:hidden">
                        {" · "}
                        {t("aboutMinutes", { n: kickMinutes(v.duration) })}
                      </span>
                    )}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      </Appear>

      <StartupQuestion />

      <section className="mt-14">
        <div className="flex min-h-9 flex-wrap items-center justify-between gap-x-4">
          <h2 className="text-lg font-semibold">{t("streams")}</h2>
          {followed.data && (
            <p
              className="flex items-center gap-1 text-sm text-muted-foreground"
              title={t("followHint")}
            >
              <Bell aria-hidden className="mr-1 size-4" />
              {t("following", { c: followed.data.channel })}
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label={t("unfollow")}
                title={t("unfollow")}
                onClick={() => follow.mutate(null)}
              >
                <X />
              </Button>
            </p>
          )}
        </div>
        {streams.isPending && (
          <div className="mt-3 space-y-2">
            <Skeleton className="h-21 rounded-xl" />
            <Skeleton className="h-21 rounded-xl" />
          </div>
        )}
        {streams.error && (
          <p className="mt-2 text-sm text-destructive">
            {errorText(streams.error)}
          </p>
        )}
        {streams.data?.length === 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl bg-card p-4">
            <p className="min-w-48 flex-1 text-sm text-muted-foreground">
              {t("emptyStreams")}
              <span className="mt-1 block">{t("staysHint")}</span>
            </p>
            <Button
              variant="secondary"
              disabled={sample.isPending}
              onClick={() => sample.mutate()}
            >
              {sample.isPending ? (
                <LoaderCircle className="animate-spin" />
              ) : (
                <Play />
              )}
              {t("trySample")}
            </Button>
          </div>
        )}
        {!!streams.data?.length && (
          <ul className="-mx-3 mt-2">
            {streams.data.map((s) => (
              <li key={s.id}>
                <StreamRow stream={s} locale={locale} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function StreamRow({ stream: s, locale }: { stream: Stream; locale: string }) {
  const facts = [
    s.platform === "file" && !s.sample ? t("fileSource") : s.channel,
    day(s.started || s.created, locale),
    s.duration ? clock(s.duration) : "",
  ].filter(Boolean)
  const running = active(s.scan)
  return (
    <Link
      href={`/yayin/${s.id}`}
      onPointerEnter={() =>
        queryClient.prefetchQuery(get<StreamDetail>(`/streams/${s.id}`))
      }
      className="flex items-center gap-4 rounded-xl p-3 transition-colors outline-none hover:bg-card focus-visible:bg-accent"
    >
      <span className="flex aspect-video w-28 shrink-0 items-end overflow-hidden rounded-lg bg-muted sm:w-36">
        {s.cover ? (
          <img
            src={`/api/clips/${s.cover}/poster`}
            alt=""
            className="size-full object-cover"
            loading="lazy"
          />
        ) : (
          <Sparkline values={s.hype} />
        )}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate font-medium">
          {s.title || (s.scan?.state === "failed" ? s.url : t("untitled"))}
        </span>
        <span className="mt-0.5 block truncate text-sm text-muted-foreground tabular-nums">
          {facts.join(" · ")}
        </span>
        <span className="mt-0.5 block truncate text-sm tabular-nums">
          {running
            ? `${s.scan!.message ? t(`stage_${s.scan!.message}` as Key) : t("queued")} ${t("percent", { n: Math.round(s.scan!.progress * 100) })}`
            : s.scan?.state === "failed"
              ? t("scanFailed")
              : s.scan?.state === "cancelled" && !s.clips
                ? t("scanCancelled")
                : s.rendered
                  ? t("renderedCount", { n: s.rendered })
                  : s.kept
                    ? t("keptCount", { n: s.kept })
                    : t("clipsCount", { n: s.clips })}
        </span>
      </span>
    </Link>
  )
}
