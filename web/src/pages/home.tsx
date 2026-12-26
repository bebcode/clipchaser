import { useMutation, useQuery } from "@tanstack/react-query"
import { ArrowRight, FileVideo, LoaderCircle } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"
import { useLocation } from "wouter"

import { ErrorNote, toastError } from "@/components/error-note"
import { ChannelVideos } from "@/components/channel-videos"
import { SampleButton } from "@/components/sample-button"
import { Appear } from "@/components/ui/appear"
import { Button } from "@/components/ui/button"
import { VideoDrop } from "@/components/video-drop"
import {
  api,
  get,
  queryClient,
  upload,
  type ChannelVideo,
  type Stream,
} from "@/lib/api"
import { t, useLocale } from "@/lib/i18n"
import { shake } from "@/lib/nudge"

const CHANNEL =
  /^(https?:\/\/)?((www|m)\.)?(kick\.com|twitch\.tv)\/[\w-]+(\/videos)?\/?([?#].*)?$/i

/** One thing to do here: give a stream. The list of them has a page of its own. */
export function Home() {
  useLocale()
  const [, go] = useLocation()
  const [link, setLink] = useState("")
  const [missing, setMissing] = useState(false) // pressed without a link
  const [copied, setCopied] = useState<number | null>(null)
  const abort = useRef<AbortController | null>(null)
  const picker = useRef<HTMLInputElement>(null)
  const field = useRef<HTMLInputElement>(null)
  const bar = useRef<HTMLFormElement>(null)
  const { data: streams } = useQuery(get<Stream[]>("/streams"))

  const here = useRef(false)
  useEffect(() => {
    here.current = true
    return () => {
      here.current = false
    }
  }, [])
  // whoever went to another page meanwhile is told, and not pulled away from it
  const open = (stream: Stream) => {
    queryClient.invalidateQueries({ queryKey: ["/streams"] })
    if (here.current) go(`/yayin/${stream.id}`)
    else toast.success(t("streamAdded"))
  }
  const away = (e: Error) => {
    if (!here.current) toastError(e)
  }
  const add = useMutation({
    mutationFn: (url: string) =>
      api<Stream>("/streams", { method: "POST", json: { url } }),
    onSuccess: open,
    onError: away,
  })
  const channel = useMutation({
    mutationFn: (url: string) =>
      api<ChannelVideo[]>(`/channel?url=${encodeURIComponent(url)}`),
  })
  const file = useMutation({
    mutationFn: (f: File) => {
      abort.current = new AbortController()
      setCopied(0)
      return upload(f, setCopied, abort.current.signal)
    },
    onSuccess: open,
    onError: away,
    onSettled: () => setCopied(null),
  })
  const reset = () => {
    for (const old of [add, channel, file]) old.reset()
  }
  const submit = () => {
    const url = link.trim()
    reset()
    if (!url) {
      setMissing(true)
      shake(bar.current)
      field.current?.focus()
    } else if (CHANNEL.test(url)) channel.mutate(url)
    else add.mutate(url)
  }
  const failed =
    add.error ??
    channel.error ??
    (file.error?.message === "cancelled" ? null : file.error)
  useEffect(() => {
    if (failed) shake(bar.current)
  }, [failed])
  const busy = add.isPending || channel.isPending

  return (
    <div data-fill className="mx-auto w-full max-w-2xl px-4 pt-6 pb-22">
      <h1 className="text-center text-3xl font-semibold tracking-tight text-balance">
        {t("newTitle")}
      </h1>
      <form
        ref={bar}
        className="mt-7 flex items-center gap-1 rounded-2xl border bg-card p-1.5 transition-colors focus-within:border-foreground/35 has-aria-invalid:border-destructive"
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <input
          ref={field}
          aria-label={t("linkLabel")}
          aria-invalid={missing || !!failed || undefined}
          aria-describedby="link-help"
          className="h-11 min-w-0 flex-1 bg-transparent px-3 text-base outline-none placeholder:text-muted-foreground"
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
      <p id="link-help" className="mt-4 text-center text-sm text-balance">
        {missing || failed ? (
          <span role="alert" className="block rise text-destructive">
            {failed ? <ErrorNote error={failed} /> : t("linkMissing")}
          </span>
        ) : (
          <span className="text-muted-foreground">{t("linkHint")}</span>
        )}
      </p>

      <div className="mt-3 flex min-h-9 flex-wrap items-center justify-center gap-1 text-sm">
        {copied === null ? (
          <>
            <Button variant="ghost" onClick={() => picker.current?.click()}>
              <FileVideo /> {t("chooseFile")}
            </Button>
            {streams?.length === 0 && <SampleButton variant="ghost" />}
          </>
        ) : (
          <>
            <span role="status" className="px-2 tabular-nums">
              {t("uploading")} {t("percent", { n: Math.round(copied * 100) })}
            </span>
            <Button variant="ghost" onClick={() => abort.current?.abort()}>
              {t("cancel")}
            </Button>
          </>
        )}
      </div>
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
      <VideoDrop disabled={file.isPending} onDrop={file.mutate} />

      <Appear show={!!channel.data}>
        {channel.data && (
          <ChannelVideos
            channel={channel.variables}
            videos={channel.data}
            disabled={add.isPending}
            onPick={(url) => add.mutate(url)}
          />
        )}
      </Appear>
    </div>
  )
}
