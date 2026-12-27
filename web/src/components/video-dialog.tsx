import { ErrorNote } from "@/components/error-note"
import { useQuery } from "@tanstack/react-query"
import { Check, Download, SlidersHorizontal, X } from "lucide-react"
import { useRef, useState } from "react"
import { Link } from "wouter"

import { ResultPlayer } from "@/components/clip-player"
import { Share } from "@/components/share"
import { Button, buttonVariants } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogTitle,
} from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import { get, type ClipDetail, type Profile, type Video } from "@/lib/api"
import { keptParts, sourceTime } from "@/lib/cuts"
import { clock } from "@/lib/format"
import { t } from "@/lib/i18n"
import { useDraft } from "@/lib/use-draft"
import { cn } from "@/lib/utils"

/** The finished video, and beside it everything an upload page asks for. */
export function VideoDialog({
  video: open,
  onClose,
  onMark,
}: {
  /** undefined: closed */
  video?: Video
  onClose: () => void
  onMark: (shared: boolean) => void
}) {
  const player = useRef<HTMLVideoElement>(null)
  // stays in the window while that fades away
  const [video, setVideo] = useState(open)
  if (open && open !== video) setVideo(open)
  return (
    <Dialog open={!!open} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="flex max-h-[92svh] w-[min(56rem,calc(100vw-1.5rem))] gap-5 overflow-hidden p-4 max-md:flex-col max-md:overflow-y-auto">
        {video && (
          <>
            <div className="aspect-[9/16] h-[min(80svh,42rem)] shrink-0 self-center overflow-hidden rounded-lg max-md:h-[55svh]">
              <ResultPlayer
                video={player}
                src={`/api/clips/${video.id}/output?v=${video.output.at}`}
                length={video.output.duration}
                onToggle={() => {
                  const v = player.current
                  if (v?.paused) void v.play()
                  else v?.pause()
                }}
              />
            </div>
            <div className="flex min-w-0 flex-1 flex-col">
              <div className="flex items-start gap-2 pb-3">
                <div className="min-w-0 flex-1">
                  <DialogTitle className="truncate text-lg font-semibold">
                    {video.title || clock(video.start)}
                  </DialogTitle>
                  <p className="truncate text-muted-foreground">
                    {video.stream}
                  </p>
                </div>
                <DialogClose
                  render={
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={t("closeWindow")}
                      title={t("closeWindow")}
                    />
                  }
                >
                  <X />
                </DialogClose>
              </div>
              <div className="min-h-0 flex-1 md:-mr-4 md:overflow-y-auto md:pr-4">
                <Details key={video.id} id={video.id} player={player} />
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-4">
                <a
                  href={`/api/clips/${video.id}/output?download=1`}
                  className={buttonVariants({
                    variant: video.shared_at ? "secondary" : "default",
                  })}
                >
                  <Download /> {t("download")}
                </a>
                <Button
                  variant="secondary"
                  aria-pressed={!!video.shared_at}
                  onClick={() => onMark(!video.shared_at)}
                >
                  <Check className={cn(video.shared_at && "text-primary")} />
                  {t(video.shared_at ? "sharedOn" : "markShared")}
                </Button>
                <Link
                  href={`/klip/${video.id}`}
                  className={buttonVariants({ variant: "ghost" })}
                >
                  <SlidersHorizontal /> {t("edit")}
                </Link>
              </div>
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

type Player = React.RefObject<HTMLVideoElement | null>

function Details({ id, player }: { id: string; player: Player }) {
  const { data: clip, error } = useQuery(get<ClipDetail>(`/clips/${id}`))
  const { data: profile } = useQuery(get<Profile>("/profile"))
  if (error)
    return (
      <p className="text-destructive">
        <ErrorNote error={error} />
      </p>
    )
  if (!clip || !profile) return <Skeleton className="h-64 rounded-xl" />
  return <Texts clip={clip} profile={profile} player={player} />
}

function Texts({
  clip,
  profile,
  player,
}: {
  clip: ClipDetail
  profile: Profile
  player: Player
}) {
  const { edit, title, description, change, save } = useDraft(clip)
  return (
    <Share
      clip={clip}
      edit={edit}
      profile={profile}
      title={title}
      text={description}
      onTitle={(title) => change({ title })}
      onText={(description) => change({ description })}
      onSave={save}
      // the cover asks for a second of the source, the player shows the cut video
      now={() => sourceTime(player.current?.currentTime ?? 0, keptParts(edit))}
    />
  )
}
