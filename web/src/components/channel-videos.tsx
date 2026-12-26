import { FollowButton } from "@/components/follow"
import type { ChannelVideo } from "@/lib/api"
import { clock, day, kickMinutes } from "@/lib/format"
import { t, useLocale } from "@/lib/i18n"

/** The link was a channel's: which of its streams? */
export function ChannelVideos({
  channel,
  videos,
  disabled,
  onPick,
}: {
  /** its link */
  channel: string
  videos: ChannelVideo[]
  disabled: boolean
  onPick: (url: string) => void
}) {
  const locale = useLocale()
  return (
    <section className="px-3 pt-10">
      <div className="flex min-h-9 flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 className="text-lg font-semibold">{t("chooseStream")}</h2>
        <FollowButton url={channel} />
      </div>
      {!videos.length && (
        <p className="mt-2 text-sm text-muted-foreground">{t("noVideos")}</p>
      )}
      <ul className="-mx-3 mt-2">
        {videos.map((v) => (
          <li key={v.url}>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onPick(v.url)}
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
  )
}
