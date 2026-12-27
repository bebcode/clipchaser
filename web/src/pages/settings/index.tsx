import { useQuery } from "@tanstack/react-query"
import {
  AppWindow,
  Captions,
  Clapperboard,
  CircleUser,
  HardDrive,
  Scissors,
  type LucideIcon,
} from "lucide-react"
import type { ComponentType } from "react"
import { Link } from "wouter"

import { ErrorNote } from "@/components/error-note"
import { Page, PageHeader } from "@/components/page"
import { Skeleton } from "@/components/ui/skeleton"
import { get, type Profile } from "@/lib/api"
import { t, useLocale, type Key } from "@/lib/i18n"
import { useProfileForm, type ProfileFields } from "@/lib/profile-form"
import { AppSettings } from "@/pages/settings/app"
import { CaptionSettings } from "@/pages/settings/captions"
import { ChannelSettings } from "@/pages/settings/channel"
import { ClipSettings } from "@/pages/settings/clips"
import { StorageSettings } from "@/pages/settings/storage"
import { VideoSettings } from "@/pages/settings/video"

type Section = { id: string; label: Key; icon: LucideIcon } & (
  | { fields: ComponentType<ProfileFields> }
  /** works without the profile */
  | { content: ComponentType }
)

/** A new setting goes into the section it belongs to; a new section is one line here. `id` is its address. */
const SECTIONS: Section[] = [
  { id: "kanal", label: "channel", icon: CircleUser, fields: ChannelSettings },
  { id: "klipler", label: "clips", icon: Scissors, fields: ClipSettings },
  { id: "altyazi", label: "captions", icon: Captions, fields: CaptionSettings },
  { id: "video", label: "asVideo", icon: Clapperboard, fields: VideoSettings },
  { id: "uygulama", label: "app", icon: AppWindow, content: AppSettings },
  {
    id: "depolama",
    label: "storageTab",
    icon: HardDrive,
    content: StorageSettings,
  },
]

export function SettingsPage({ section }: { section?: string }) {
  useLocale()
  const { data, error } = useQuery(get<Profile>("/profile"))
  const { form, set, state } = useProfileForm(data)
  const open = SECTIONS.find((s) => s.id === section) ?? SECTIONS[0]
  return (
    <Page width="medium">
      <PageHeader
        title={t("settings")}
        meta={<p role="status">{t(state)}</p>}
      />
      <div className="mt-6 grid items-start gap-6 md:grid-cols-[11rem_1fr] md:gap-10">
        <SectionMenu open={open.id} />
        <section
          key={open.id}
          aria-labelledby="section"
          className="min-w-0 rise space-y-6"
        >
          <h2 id="section" className="text-lg font-semibold max-md:sr-only">
            {t(open.label)}
          </h2>
          {"content" in open ? (
            <open.content />
          ) : form ? (
            <open.fields form={form} set={set} />
          ) : error ? (
            <p className="text-destructive">
              <ErrorNote error={error} />
            </p>
          ) : (
            <Skeleton className="h-64 rounded-xl" />
          )}
        </section>
      </div>
    </Page>
  )
}

function SectionMenu({ open }: { open: string }) {
  return (
    <nav
      aria-label={t("settings")}
      className="grid grid-cols-3 gap-1 md:sticky md:top-18 md:-ml-3 md:grid-cols-1 own-window:md:top-6"
    >
      {SECTIONS.map(({ id, label, icon: Icon }) => (
        <Link
          key={id}
          href={`/ayarlar/${id}`}
          aria-current={id === open ? "page" : undefined}
          className="flex h-10 items-center gap-2.5 rounded-lg px-3 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current=page]:bg-secondary aria-[current=page]:text-foreground max-md:justify-center"
        >
          <Icon aria-hidden className="size-4 shrink-0 max-sm:hidden" />
          {t(label)}
        </Link>
      ))}
    </nav>
  )
}
