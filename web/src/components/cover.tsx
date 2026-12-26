import { useMutation, useQuery } from "@tanstack/react-query"
import {
  Ban,
  Camera,
  Download,
  Image,
  ImagePlus,
  MoveVertical,
  PanelBottom,
  PanelTop,
  PictureInPicture2,
  RotateCcw,
  ScanFace,
  Sparkles,
  Trash2,
  UserRound,
  Wand2,
} from "lucide-react"
import { useCallback, useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { Button, buttonVariants } from "@/components/ui/button"
import { Colour } from "@/components/ui/colour"
import { Label } from "@/components/ui/label"
import { Scale } from "@/components/caption-style"
import { Textarea } from "@/components/ui/textarea"
import { Tiles } from "@/components/ui/tiles"
import { api, get, queryClient, type ClipDetail, type Cover } from "@/lib/api"
import { errorText, t } from "@/lib/i18n"
import { cn } from "@/lib/utils"

const AUTO: Cover = {
  text: null,
  face: null,
  at: null,
  look: null,
  kind: null,
  colour: null,
  y: null,
}
const REST = 500 // ms after the last letter or movement
const KINDS = [
  ["auto", "coverAuto", Sparkles],
  ["split", "coverSplit", PanelBottom],
  ["close", "coverClose", PanelTop],
  ["card", "coverCard", PictureInPicture2],
  ["front", "coverFront", UserRound],
  ["scene", "coverScene", Image],
] as const
/** Middle of the words when nobody moved them. */
const MIDDLE = 0.6

/** The picture that stands for the clip on YouTube. The engine makes it; here the streamer can choose differently. */
export function CoverMenu({
  clip,
  hook,
  accent,
  onSave,
  now,
}: {
  clip: ClipDetail
  hook: string
  accent: string
  /** false: could not be saved */
  onSave: () => Promise<boolean>
  now: () => number
}) {
  const { data: faces = [] } = useQuery(get<string[]>("/faces"))
  const chosen = { ...AUTO, ...clip.cover }
  const [moved, setMoved] = useState<Partial<Cover>>({}) // shown at once, sent when the hand rests
  const picker = useRef<HTMLInputElement>(null)
  const timer = useRef(0)
  const waiting = useRef<Partial<Cover>>({})

  const choose = useMutation({
    mutationFn: async (part: Partial<Cover>) => {
      if (!(await onSave())) return
      const latest =
        queryClient.getQueryData<ClipDetail>([`/clips/${clip.id}`])?.cover ??
        AUTO
      const saved = await api<ClipDetail>(`/clips/${clip.id}/cover`, {
        method: "PUT",
        json: { ...latest, ...part },
      })
      queryClient.setQueryData<ClipDetail>(
        [`/clips/${clip.id}`],
        (c) => c && { ...c, ...saved }
      )
    },
    scope: { id: `cover-${clip.id}` }, // one after the other
    onError: (e) => toast.error(errorText(e)),
  })
  const add = useMutation({
    mutationFn: (file: File) =>
      api<{ id: string }>("/faces", { method: "POST", body: file }),
    onSuccess: async ({ id }) => {
      await queryClient.invalidateQueries({ queryKey: ["/faces"] })
      choose.mutate({ face: id })
    },
    onError: (e) => toast.error(errorText(e)),
  })
  const remove = useMutation({
    mutationFn: (id: string) => api(`/faces/${id}`, { method: "DELETE" }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["/faces"] })
      choose.mutate({ face: null })
    },
    onError: (e) => toast.error(errorText(e)),
  })
  const { mutate } = choose
  const send = useCallback(() => {
    window.clearTimeout(timer.current)
    const part = waiting.current
    waiting.current = {}
    if (Object.keys(part).length) mutate(part)
  }, [mutate])
  useEffect(() => send, [send]) // leaving the tab right after a change
  /** Words, colour and place change quickly: only the last value is made. */
  const drag = (part: Partial<Cover>) => {
    setMoved((m) => ({ ...m, ...part }))
    waiting.current = { ...waiting.current, ...part }
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(send, REST)
  }
  const busy = choose.isPending || add.isPending || remove.isPending
  const face =
    chosen.face && ["clip", "none", ...faces].includes(chosen.face)
      ? chosen.face
      : "auto"
  const own = faces.includes(face)
  const picture = `/api/clips/${clip.id}/cover`

  return (
    <section aria-label={t("cover")} className="space-y-4 border-t pt-5">
      <div>
        <p className="font-medium">{t("cover")}</p>
        <p className="mt-1 text-muted-foreground">{t("coverHint")}</p>
      </div>
      <div className="flex gap-4">
        <img
          src={`${picture}?v=${clip.cover_at ?? 0}-${clip.revision}`}
          alt={t("cover")}
          aria-busy={busy}
          className={cn(
            "aspect-[9/16] w-36 shrink-0 self-start rounded-lg bg-secondary object-cover transition-opacity",
            busy && "opacity-50"
          )}
        />
        <div className="min-w-0 flex-1 space-y-2">
          <Label htmlFor="cover-text">{t("coverText")}</Label>
          <Textarea
            id="cover-text"
            rows={2}
            maxLength={80}
            className="min-h-0 resize-none"
            value={moved.text ?? chosen.text ?? hook}
            onChange={(e) => {
              const text = e.target.value.split("\n").slice(0, 2).join("\n")
              drag({ text })
            }}
          />
          <Button
            size="sm"
            variant="secondary"
            className="w-full"
            disabled={busy}
            onClick={() => choose.mutate({ at: Math.round(now() * 100) / 100 })}
          >
            <Camera /> {t("coverMoment")}
          </Button>
          {chosen.at !== null && (
            <Button
              size="sm"
              variant="ghost"
              className="w-full"
              disabled={busy}
              onClick={() => choose.mutate({ at: null })}
            >
              <Wand2 /> {t("coverMomentAuto")}
            </Button>
          )}
          {clip.edit.cam && clip.edit.layout === "cam" && (
            <Button
              size="sm"
              variant={chosen.look === null ? "secondary" : "ghost"}
              className="w-full"
              disabled={busy}
              onClick={() =>
                choose.mutate(
                  chosen.look === null
                    ? { look: Math.round(now() * 100) / 100, face: null }
                    : { look: null }
                )
              }
            >
              <ScanFace />{" "}
              {t(chosen.look === null ? "coverLook" : "coverLookAuto")}
            </Button>
          )}
          <a
            href={`${picture}?download=1`}
            className={cn(
              buttonVariants({ size: "sm", variant: "secondary" }),
              "w-full"
            )}
          >
            <Download /> {t("coverDownload")}
          </a>
        </div>
      </div>
      <div className="space-y-2">
        <p className="text-sm font-medium">{t("coverKind")}</p>
        <Tiles
          label={t("coverKind")}
          value={chosen.kind ?? "auto"}
          onPick={(v) => choose.mutate({ kind: v === "auto" ? null : v })}
          options={KINDS.map(([value, label, Icon]) => ({
            value,
            label: t(label),
            icon: <Icon />,
          }))}
        />
      </div>
      <div className="space-y-1">
        <div className="flex h-10 items-center justify-between">
          <Label htmlFor="cover-colour">{t("coverColour")}</Label>
          <Colour
            id="cover-colour"
            value={moved.colour ?? chosen.colour ?? accent}
            onChange={(colour) => drag({ colour })}
          />
        </div>
        <Scale
          icon={MoveVertical}
          label={t("coverHeight")}
          shown={t("percent", {
            n: Math.round((moved.y ?? chosen.y ?? MIDDLE) * 100),
          })}
          min={0.1}
          max={0.9}
          step={0.01}
          value={moved.y ?? chosen.y ?? MIDDLE}
          onChange={(y) => drag({ y })}
        />
      </div>
      <div className="space-y-2">
        <p className="text-sm font-medium">{t("coverFace")}</p>
        <Tiles
          label={t("coverFace")}
          value={face}
          onPick={(v) => choose.mutate({ face: v === "auto" ? null : v })}
          options={[
            { value: "auto", label: t("coverAuto"), icon: <Sparkles /> },
            { value: "clip", label: t("coverClip"), icon: <Camera /> },
            { value: "none", label: t("coverNone"), icon: <Ban /> },
            ...faces.map((id, i) => ({
              value: id,
              label: t("coverFaceN", { n: i + 1 }),
              icon: (
                <img
                  src={`/api/faces/${id}`}
                  alt=""
                  loading="lazy"
                  className="h-16 w-full rounded-md object-cover object-top"
                />
              ),
            })),
          ]}
        />
        <div className="flex flex-wrap gap-2 pt-1">
          <Button
            size="sm"
            variant="secondary"
            disabled={busy}
            onClick={() => picker.current?.click()}
          >
            <ImagePlus /> {t("coverAdd")}
          </Button>
          {own && (
            <Button
              size="sm"
              variant="ghost"
              disabled={busy}
              onClick={() => remove.mutate(face)}
            >
              <Trash2 /> {t("coverRemove")}
            </Button>
          )}
          {JSON.stringify(chosen) !== JSON.stringify(AUTO) && (
            <Button
              size="sm"
              variant="ghost"
              disabled={busy}
              onClick={() => {
                window.clearTimeout(timer.current)
                waiting.current = {}
                setMoved({})
                choose.mutate(AUTO)
              }}
            >
              <RotateCcw /> {t("coverReset")}
            </Button>
          )}
          <input
            ref={picker}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            hidden
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) add.mutate(file)
              e.target.value = ""
            }}
          />
        </div>
      </div>
    </section>
  )
}
