import { useMutation, useQuery } from "@tanstack/react-query"
import {
  AtSign,
  AudioLines,
  Ban,
  Bell,
  BadgeCheck,
  BookA,
  ChevronDown,
  CircleUser,
  Download,
  Ear,
  EyeOff,
  Film,
  Globe,
  HardDrive,
  Languages,
  Layers,
  LifeBuoy,
  LoaderCircle,
  MessageSquareText,
  MicOff,
  Music,
  Palette,
  Power,
  RefreshCw,
  Share2,
  Stamp,
  Trash2,
  Tv,
  UserPlus,
} from "lucide-react"
import { useEffect, useRef, useState, type ReactNode } from "react"
import { toast } from "sonner"
import { Link } from "wouter"

import { Dictionary } from "@/components/dictionary"
import { OpeningSoundPicker } from "@/components/opening-style"
import { InstallButton, LookButton, useVersion } from "@/components/new-version"
import { PlaceButton } from "@/components/place"
import { ReportButton } from "@/components/report"
import { Row } from "@/components/row"
import { SpeechModels } from "@/components/speech-models"
import { useStartup } from "@/components/startup"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Colour } from "@/components/ui/colour"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import {
  api,
  get,
  queryClient,
  saveProfile,
  type Health,
  type Profile,
  type Storage,
} from "@/lib/api"
import { gigabytes, size } from "@/lib/format"
import {
  errorText,
  setLocale,
  t,
  useLocale,
  type Key,
  type Locale,
} from "@/lib/i18n"
import { cn } from "@/lib/utils"

const LANGUAGES = {
  tr: "Türkçe",
  en: "English",
  de: "Deutsch",
  es: "Español",
  fr: "Français",
  pt: "Português",
  ar: "العربية",
  ru: "Русский",
}
const PANEL = { tr: "Türkçe", en: "English" }

export function SettingsPage() {
  useLocale()
  const { data, error } = useQuery(get<Profile>("/profile"))
  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-10">
      <h1 className="text-2xl font-semibold tracking-tight">{t("settings")}</h1>
      {error && <p className="mt-4 text-destructive">{errorText(error)}</p>}
      {!data && !error && <Skeleton className="mt-8 h-96 rounded-xl" />}
      {data && <ProfileForm profile={data} />}
      <AppSettings />
      <Privacy />
    </div>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-10">
      <h2 className="text-lg font-semibold">{title}</h2>
      <div className="mt-3 divide-y rounded-xl border bg-card">{children}</div>
    </section>
  )
}

const TOGGLES = {
  auto: BadgeCheck,
  listen: Ear,
  watermark: Stamp,
  outro: UserPlus,
  censor: MicOff,
}

function Choice({
  id,
  value,
  options,
  onChange,
}: {
  id: string
  value: string
  options: Record<string, string>
  onChange: (v: string) => void
}) {
  return (
    <Select
      items={options}
      value={value}
      onValueChange={(v) => v && onChange(v)}
    >
      <SelectTrigger id={id} className="w-44">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {Object.entries(options).map(([v, label]) => (
          <SelectItem key={v} value={v}>
            {label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

function ProfileForm({ profile }: { profile: Profile }) {
  const [form, setForm] = useState(profile)
  const [words, setWords] = useState(profile.censor_words.join(", "))
  const picker = useRef<HTMLInputElement>(null)
  // what was changed and is not saved yet; only this is sent, the rest may have changed elsewhere
  const changed = useRef<Partial<Profile>>({})
  const timer = useRef<number>(undefined)
  const set = <K extends keyof Profile>(key: K, value: Profile[K]) => {
    setForm((f) => ({ ...f, [key]: value }))
    changed.current = { ...changed.current, [key]: value }
    clearTimeout(timer.current)
    timer.current = window.setTimeout(() => save.mutate(), 500)
  }
  const done = (saved: Profile) => {
    queryClient.setQueryData(["/profile"], saved)
    // captions depend on the language and the censor list
    queryClient.invalidateQueries({
      predicate: (q) => String(q.queryKey[0]).startsWith("/clips/"),
    })
  }
  const save = useMutation({
    mutationFn: async () => {
      const change = changed.current
      changed.current = {}
      try {
        return await saveProfile(() => change)
      } catch (e) {
        changed.current = { ...change, ...changed.current } // goes along with the next change
        throw e
      }
    },
    scope: { id: "profile" }, // one after the other
    onSuccess: done,
    onError: (e) => toast.error(errorText(e)),
  })
  const flush = useRef(save.mutate)
  useEffect(() => {
    flush.current = save.mutate
  })
  useEffect(
    () => () => {
      clearTimeout(timer.current)
      if (Object.keys(changed.current).length) flush.current()
    },
    []
  )
  const avatar = useMutation({
    mutationFn: (file: File | null) =>
      api<Profile>(
        "/profile/avatar",
        file ? { method: "PUT", body: file } : { method: "DELETE" }
      ),
    onSuccess: done,
    onError: (e) => toast.error(errorText(e)),
  })
  const toggle = (
    key: "auto" | "listen" | "watermark" | "outro" | "censor",
    label: Key,
    hint?: Key
  ) => (
    <Row icon={TOGGLES[key]} label={t(label)} hint={hint && t(hint)} id={key}>
      <Switch
        id={key}
        checked={form[key]}
        onCheckedChange={(v) => set(key, v)}
      />
    </Row>
  )
  const builtin = form.censor_builtin[form.language] ?? []
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        save.mutate()
      }}
    >
      <p role="status" className="mt-1 text-sm text-muted-foreground">
        {t(save.isPending ? "saving" : save.isSuccess ? "saved" : "autoSave")}
      </p>
      <Section title={t("channel")}>
        <Row icon={Tv} label={t("channelName")} id="name">
          <Input
            id="name"
            className="w-56"
            maxLength={40}
            value={form.name}
            onChange={(e) => set("name", e.target.value)}
          />
        </Row>
        <Row icon={AtSign} label={t("handle")} id="handle">
          <Input
            id="handle"
            className="w-56"
            maxLength={40}
            placeholder="@"
            value={form.handle}
            onChange={(e) => set("handle", e.target.value)}
          />
        </Row>
        <Row icon={CircleUser} label={t("avatar")}>
          <div className="flex items-center gap-2">
            {profile.avatar && (
              <img
                src={`/api/profile/avatar?v=${profile.avatar}`}
                alt=""
                className="size-9 rounded-full"
              />
            )}
            <Button
              type="button"
              variant="secondary"
              disabled={avatar.isPending}
              onClick={() => picker.current?.click()}
            >
              {t("upload")}
            </Button>
            {profile.avatar && (
              <Button
                type="button"
                variant="ghost"
                disabled={avatar.isPending}
                onClick={() => avatar.mutate(null)}
              >
                {t("remove")}
              </Button>
            )}
            <input
              ref={picker}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              hidden
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) avatar.mutate(f)
                e.target.value = ""
              }}
            />
          </div>
        </Row>
        <Row
          icon={Palette}
          label={t("accent")}
          hint={t("accentHint")}
          id="accent"
        >
          <Colour
            id="accent"
            value={form.accent}
            onChange={(v) => set("accent", v)}
          />
        </Row>
      </Section>

      <Section title={t("clips")}>
        <Row icon={Languages} label={t("language")} id="language">
          <Choice
            id="language"
            value={form.language}
            options={LANGUAGES}
            onChange={(v) => set("language", v)}
          />
        </Row>
        <Row
          icon={Layers}
          label={t("clipCount")}
          hint={t("clipCountHint")}
          id="count"
        >
          <Input
            id="count"
            type="number"
            min={1}
            max={20}
            placeholder={t("auto")}
            className="w-20 text-right tabular-nums"
            value={form.clip_count ?? ""}
            onChange={(e) =>
              set("clip_count", e.target.value ? Number(e.target.value) : null)
            }
          />
        </Row>
        <Row icon={AudioLines} label={t("model")} hint={t("modelHint")}>
          <SpeechModels chosen={profile.model} />
        </Row>
        <Row icon={BookA} label={t("dictionary")} hint={t("dictionaryHint")}>
          <Dictionary fixes={profile.dictionary} />
        </Row>
        {toggle("listen", "listen", "listenHint")}
        {toggle("auto", "autoKeep", "autoKeepHint")}
        <Row icon={Music} label={t("hookSound")} id="opening-sound">
          <div className="w-full">
            <OpeningSoundPicker
              className="sm:grid-cols-4"
              style={form.hook}
              own={profile.own_sound}
              onChange={(hook) => set("hook", hook)}
            />
          </div>
        </Row>
        {toggle("watermark", "watermark")}
        {toggle("outro", "outro", "outroHint")}
        {form.outro && (
          <Row icon={MessageSquareText} label={t("outroText")} id="outro_text">
            <Input
              id="outro_text"
              className="w-56"
              maxLength={32}
              value={form.outro_text}
              onChange={(e) => set("outro_text", e.target.value)}
            />
          </Row>
        )}
        <Row
          icon={Share2}
          label={t("shareText")}
          hint={t("shareTextHint")}
          id="share_text"
        >
          <Textarea
            id="share_text"
            rows={3}
            maxLength={1000}
            className="w-full"
            placeholder={t("shareTextPlaceholder")}
            value={form.share_text}
            onChange={(e) => set("share_text", e.target.value)}
          />
        </Row>
        {toggle("censor", "censor", "censorHint")}
        {form.censor && (
          <Row
            icon={Ban}
            label={t("censorWords")}
            hint={t("censorWordsHint")}
            id="words"
          >
            <Textarea
              id="words"
              rows={2}
              className="w-full"
              value={words}
              onChange={(e) => {
                setWords(e.target.value)
                set(
                  "censor_words",
                  e.target.value
                    .split(",")
                    .map((w) => w.trim())
                    .filter(Boolean)
                )
              }}
            />
          </Row>
        )}
        {form.censor && builtin.length > 0 && (
          <details className="group px-4 py-3">
            <summary className="flex min-h-8 cursor-pointer items-center font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
              {t("builtinList", {
                n: builtin.filter((w) => !form.censor_allowed.includes(w))
                  .length,
                all: builtin.length,
              })}
              <ChevronDown className="ml-auto size-4 text-muted-foreground transition-transform group-open:rotate-180" />
            </summary>
            <p className="mt-1 text-muted-foreground">{t("builtinHint")}</p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {builtin.map((word) => {
                const on = !form.censor_allowed.includes(word)
                return (
                  <Button
                    key={word}
                    type="button"
                    size="sm"
                    variant={on ? "secondary" : "ghost"}
                    aria-pressed={on}
                    className={cn(!on && "text-muted-foreground line-through")}
                    onClick={() =>
                      set(
                        "censor_allowed",
                        on
                          ? [...form.censor_allowed, word]
                          : form.censor_allowed.filter((w) => w !== word)
                      )
                    }
                  >
                    {word}
                  </Button>
                )
              })}
            </div>
          </details>
        )}
      </Section>
    </form>
  )
}

function AppSettings() {
  const locale = useLocale()
  const { data } = useQuery(get<Health>("/health"))
  const { data: profile } = useQuery(get<Profile>("/profile"))
  const { data: version } = useVersion()
  const notify = useMutation({
    mutationFn: (on: boolean) =>
      saveProfile(() => ({ notify: on ? locale : "" })),
    onError: (e) => toast.error(errorText(e)),
  })
  const startup = useStartup()
  const folder = useMutation({
    mutationFn: () => api("/folder", { method: "POST" }),
    onError: (e) => toast.error(errorText(e)),
  })
  const update = useMutation({
    mutationFn: () => api("/update", { method: "POST" }),
    onSuccess: () => toast.success(t("updated")),
    onError: (e) => toast.error(errorText(e)),
  })
  return (
    <Section title={t("app")}>
      <Row icon={Globe} label={t("panelLanguage")} id="panel">
        <Choice
          id="panel"
          value={locale}
          options={PANEL}
          onChange={(v) => setLocale(v as Locale)}
        />
      </Row>
      {data?.can_notify && profile && (
        <Row icon={Bell} label={t("notify")} hint={t("notifyHint")} id="notify">
          <Switch
            id="notify"
            checked={!!profile.notify}
            disabled={notify.isPending}
            onCheckedChange={(on) => notify.mutate(on)}
          />
        </Row>
      )}
      {data?.can_start && (
        <Row
          icon={Power}
          label={t("startup")}
          hint={t("startupHint")}
          id="startup"
        >
          <Switch
            id="startup"
            checked={data.starts}
            disabled={startup.isPending}
            onCheckedChange={(on) => startup.mutate(on)}
          />
        </Row>
      )}
      {version && (
        <Row icon={RefreshCw} label={t("programVersion")}>
          <div className="flex items-center gap-3">
            <span className="text-sm text-muted-foreground tabular-nums">
              {version.current}
              {!version.newest && ` · ${t("newest")}`}
            </span>
            {version.newest ? (
              <InstallButton version={version} />
            ) : (
              <LookButton />
            )}
          </div>
        </Row>
      )}
      <Row icon={Download} label={t("downloader")} hint={t("downloaderHint")}>
        <div className="flex items-center gap-3">
          <span className="text-sm text-muted-foreground tabular-nums">
            {data?.ytdlp}
          </span>
          <Button
            variant="secondary"
            disabled={update.isPending}
            onClick={() => update.mutate()}
          >
            {update.isPending && <LoaderCircle className="animate-spin" />}
            {t("update")}
          </Button>
        </div>
      </Row>
      <Row icon={HardDrive} label={t("storage")} hint={data?.data}>
        <div className="flex items-center gap-3">
          <span className="text-sm tabular-nums">
            {data && gigabytes(data.free, locale)}
          </span>
          <Button variant="secondary" onClick={() => folder.mutate()}>
            {t("openFolder")}
          </Button>
          {data?.can_move && <PlaceButton />}
        </div>
      </Row>
      <StorageUse />
      <Row icon={LifeBuoy} label={t("problem")} hint={t("problemHint")}>
        <ReportButton />
      </Row>
    </Section>
  )
}

function StorageUse() {
  const locale = useLocale()
  const { data } = useQuery({ ...get<Storage>("/storage"), staleTime: 0 })
  const empty = useMutation({
    mutationFn: () => api("/storage/rejected", { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries()
      toast.success(t("emptyDone"))
    },
    onError: (e) => toast.error(errorText(e)),
  })
  if (!data?.streams.length) return null
  return (
    <Row icon={Film} label={t("used")}>
      <ul className="w-full text-sm">
        {data.streams.map((s) => (
          <li key={s.id} className="flex items-center gap-4 py-1">
            <Link
              href={`/yayin/${s.id}`}
              className="min-w-0 flex-1 truncate underline-offset-4 hover:underline"
            >
              {s.title || t("untitled")}
            </Link>
            <span className="text-muted-foreground tabular-nums">
              {size(s.size, locale)}
            </span>
          </li>
        ))}
      </ul>
      {data.rejected > 0 && (
        <AlertDialog>
          <AlertDialogTrigger render={<Button variant="secondary" />}>
            <Trash2 /> {t("empty", { s: size(data.rejected, locale) })}
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>{t("emptyTitle")}</AlertDialogTitle>
              <AlertDialogDescription>{t("emptyText")}</AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>{t("cancel")}</AlertDialogCancel>
              <AlertDialogAction
                variant="destructive"
                disabled={empty.isPending}
                onClick={() => empty.mutate()}
              >
                {t("remove")}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      )}
    </Row>
  )
}

function Privacy() {
  return (
    <Section title={t("privacy")}>
      <Row icon={EyeOff} label={t("stays")} hint={t("staysHint")} />
      <Row icon={Globe} label={t("connects")} hint={t("connectsHint")} />
      <Row icon={Trash2} label={t("deletes")} hint={t("deletesHint")} />
    </Section>
  )
}
