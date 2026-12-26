import { useQuery } from "@tanstack/react-query"
import {
  Check,
  Copy,
  Copyright,
  Lightbulb,
  RotateCcw,
  Upload,
} from "lucide-react"
import { useEffect, useRef, useState, type ReactNode } from "react"
import { toast } from "sonner"
import { Link } from "wouter"

import { CoverMenu } from "@/components/cover"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  get,
  type ClipDetail,
  type Edit,
  type Profile,
  type StreamDetail,
} from "@/lib/api"
import { t } from "@/lib/i18n"
import { description, titles } from "@/lib/openings"

function CopyButton({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false)
  const timer = useRef(0)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  return (
    <Button
      size="sm"
      variant="secondary"
      disabled={!text.trim()}
      aria-label={label}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text)
        } catch {
          toast.error(t("copyFailed"))
          return
        }
        setDone(true)
        window.clearTimeout(timer.current)
        timer.current = window.setTimeout(() => setDone(false), 1500)
      }}
    >
      {done ? <Check /> : <Copy />}
      <span aria-live="polite">{t(done ? "copiedText" : "copyText")}</span>
    </Button>
  )
}

function Head({ id, children }: { id: string; children: ReactNode }) {
  const label = id === "share-title" ? "shareTitle" : "description"
  return (
    <div className="flex min-h-8 items-center justify-between gap-2">
      <Label htmlFor={id}>{t(label)}</Label>
      <div className="flex items-center gap-1">{children}</div>
    </div>
  )
}

const UPLOAD = "https://www.youtube.com/upload"

/** Everything up to the upload page, which only the streamer can finish: sending the video from here needs a Google key. */
function ToYouTube({
  clip,
  text,
  onSave,
}: {
  clip: ClipDetail
  text: string
  onSave: () => Promise<boolean>
}) {
  const [steps, setSteps] = useState(false)
  const list = useRef<HTMLOListElement>(null)
  useEffect(() => {
    // no opening animation: the new tab hides this page, and a hidden page does not animate
    if (steps) list.current?.scrollIntoView({ block: "nearest" })
  }, [steps])
  const ready = !!clip.output && clip.output.revision === clip.revision
  const start = async () => {
    if (!(await onSave())) return // the file is named after the title
    // before the new tab: a page in the background may not copy
    await navigator.clipboard
      .writeText(text)
      .catch(() => toast.error(t("copyFailed")))
    const file = document.createElement("a")
    file.href = `/api/clips/${clip.id}/output?download=1`
    file.download = ""
    file.click()
    setSteps(true)
    window.open(UPLOAD, "_blank", "noopener")
  }
  return (
    <div>
      <Button variant="secondary" disabled={!ready} onClick={start}>
        <Upload /> {t("toYouTube")}
      </Button>
      {!ready && (
        <p className="mt-2 text-muted-foreground">{t("toYouTubeLater")}</p>
      )}
      {ready && steps && (
        <ol
          ref={list}
          role="status"
          className="list-decimal space-y-1 pt-3 pl-5 text-muted-foreground"
        >
          <li>
            {t("youTubeDrop")}{" "}
            <a
              href={UPLOAD}
              target="_blank"
              rel="noreferrer"
              className="text-foreground underline underline-offset-4"
            >
              {t("youTubeOpen")}
            </a>
          </li>
          <li>{t("youTubePaste")}</li>
          <li>{t("youTubePrivate")}</li>
        </ol>
      )}
    </div>
  )
}

/** What the upload page of any platform asks for: the name and the description, ready to be copied. */
export function Share({
  clip,
  edit,
  profile,
  title,
  text,
  onTitle,
  onText,
  onSave,
  now,
}: {
  clip: ClipDetail
  edit: Edit
  profile: Profile
  title: string
  /** null: not written by the streamer */
  text: string | null
  onTitle: (title: string) => void
  onText: (text: string | null) => void
  /** false: could not be saved */
  onSave: () => Promise<boolean>
  /** where the player stands */
  now: () => number
}) {
  const { data: stream } = useQuery(
    get<StreamDetail>(`/streams/${clip.stream_id}`)
  )
  const ideas = titles(edit, clip.censored, profile.language).filter(
    (idea) => idea !== title
  )
  const shown = text ?? (stream ? description(stream, profile) : "")
  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <Head id="share-title">
          <CopyButton text={title} label={t("copyTitle")} />
        </Head>
        <Input
          id="share-title"
          maxLength={100}
          placeholder={t("titlePlaceholder")}
          value={title}
          onChange={(e) => onTitle(e.target.value)}
        />
        {ideas.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            <Lightbulb
              className="size-4 text-muted-foreground"
              aria-label={t("hookIdeas")}
            />
            {ideas.map((idea) => (
              <Button
                key={idea}
                size="sm"
                variant="secondary"
                className="h-auto min-h-8 max-w-full shrink py-1 text-left whitespace-normal"
                onClick={() => onTitle(idea)}
              >
                {idea}
              </Button>
            ))}
          </div>
        )}
      </div>
      <div className="space-y-2">
        <Head id="share-text">
          {text !== null && (
            <Button size="sm" variant="ghost" onClick={() => onText(null)}>
              <RotateCcw /> {t("descriptionReset")}
            </Button>
          )}
          <CopyButton text={shown} label={t("copyDescription")} />
        </Head>
        <Textarea
          id="share-text"
          rows={5}
          maxLength={5000}
          value={shown}
          onChange={(e) => onText(e.target.value)}
        />
        <p className="text-muted-foreground">
          {t("descriptionHint")}{" "}
          <Link
            href="/ayarlar/video"
            className="text-foreground underline underline-offset-4"
          >
            {t("settings")}
          </Link>
        </p>
      </div>
      <CoverMenu
        clip={clip}
        hook={edit.hook}
        accent={profile.accent}
        onSave={onSave}
        now={now}
      />
      <ToYouTube clip={clip} text={shown} onSave={onSave} />
      <p className="flex gap-2 text-muted-foreground">
        <Copyright aria-hidden className="mt-0.5 size-4 shrink-0" />
        {t("rightsReminder")}
      </p>
    </div>
  )
}
