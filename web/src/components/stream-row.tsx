import { Link } from "wouter"

import { Sparkline } from "@/components/hype-graph"
import {
  active,
  get,
  queryClient,
  type Stream,
  type StreamDetail,
} from "@/lib/api"
import { clock, day } from "@/lib/format"
import { t, useLocale, type Key } from "@/lib/i18n"

/** A stream in the list: its picture, what it is, and how far it is. */
export function StreamRow({ stream: s }: { stream: Stream }) {
  const locale = useLocale()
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
                : [
                    t("clipsCount", { n: s.clips }),
                    s.kept && t("keptCount", { n: s.kept }),
                    s.rendered && t("renderedCount", { n: s.rendered }),
                  ]
                    .filter(Boolean)
                    .join(" · ")}
        </span>
      </span>
    </Link>
  )
}
