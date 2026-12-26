import { useMutation, useQuery } from "@tanstack/react-query"
import {
  Ban,
  Camera,
  Download,
  ImagePlus,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { Button, buttonVariants } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Tiles } from "@/components/ui/tiles"
import { api, get, queryClient, type ClipDetail, type Cover } from "@/lib/api"
import { errorText, t } from "@/lib/i18n"
import { cn } from "@/lib/utils"

const AUTO: Cover = { text: null, face: null, at: null }
const TYPED = 700 // ms after the last letter

/** The picture that stands for the clip on YouTube. The engine makes it; here the streamer can choose differently. */
export function CoverMenu({
  clip,
  hook,
  onSave,
  now,
}: {
  clip: ClipDetail
  hook: string
  /** false: could not be saved */
  onSave: () => Promise<boolean>
  now: () => number
}) {
  const { data: faces = [] } = useQuery(get<string[]>("/faces"))
  const chosen = clip.cover ?? AUTO
  const [typed, setTyped] = useState<string | null>(null)
  const picker = useRef<HTMLInputElement>(null)
  const timer = useRef(0)
  useEffect(() => () => window.clearTimeout(timer.current), [])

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
            value={typed ?? chosen.text ?? hook}
            onChange={(e) => {
              const text = e.target.value.split("\n").slice(0, 2).join("\n")
              setTyped(text)
              window.clearTimeout(timer.current)
              timer.current = window.setTimeout(
                () => choose.mutate({ text: text === hook ? null : text }),
                TYPED
              )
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
