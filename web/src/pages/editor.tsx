import { useQuery } from "@tanstack/react-query"
import {
  ArrowLeft,
  Captions,
  Clapperboard,
  Copy,
  Crop,
  Download,
  Lightbulb,
  Palette,
  Pause,
  Pencil,
  Play,
  Plus,
  RotateCcw,
  Scissors,
  Share2,
  Sparkles,
  X,
} from "lucide-react"
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type RefObject,
} from "react"
import { toast } from "sonner"
import { Link, useLocation } from "wouter"

import { Boxes } from "@/components/boxes"
import { CaptionStyleMenu } from "@/components/caption-style"
import { ResultPlayer } from "@/components/clip-player"
import { OpeningStyleMenu } from "@/components/opening-style"
import { Breadcrumbs } from "@/components/page"
import { Player, useMuted } from "@/components/player"
import { Presets } from "@/components/presets"
import { Share } from "@/components/share"
import { Stage } from "@/components/stage"
import { FetchAgain, TaskStatus } from "@/components/task-status"
import { Timeline } from "@/components/timeline"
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
import { Appear } from "@/components/ui/appear"
import { Button, buttonVariants } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import { Tiles } from "@/components/ui/tiles"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { plain, Words } from "@/components/words"
import {
  active,
  api,
  get,
  lastTask,
  queryClient,
  saveProfile as saveParts,
  type Box,
  type Clip,
  type ClipDetail,
  type Edit,
  type Layout,
  type Profile,
  type StreamDetail,
} from "@/lib/api"
import {
  keptLength,
  keptParts,
  MOST_CUTS,
  outputTime,
  pauses,
} from "@/lib/cuts"
import { precise } from "@/lib/format"
import { errorText, t, useLocale } from "@/lib/i18n"
import { openings } from "@/lib/openings"
import { HOOK_Y, SUB_Y } from "@/lib/stage"
import { cn } from "@/lib/utils"

type Draft = {
  edit?: Partial<Edit>
  title?: string
  description?: string | null
}
type SaveState = "idle" | "saving" | "failed"
const SAVE_AFTER = 450
const LAYOUTS: Layout[] = ["cam", "blur", "fill"]
const PANEL = "relative min-h-0 overflow-y-auto p-4" // one tab of the side panel
const CUT = 2 // seconds a new cut takes out
const DEFAULT_CAM: Box = [0, 750, 586, 330]
const NEW_HIDE: Box = [660, 440, 600, 200]

function seekTo(video: RefObject<HTMLVideoElement | null>, to: number) {
  if (video.current) video.current.currentTime = to
}

function body(clip: ClipDetail, draft: Draft) {
  return {
    ...(draft.edit && { edit: { ...clip.edit, ...draft.edit } }),
    ...(draft.title !== undefined && { title: draft.title }),
    ...(draft.description !== undefined && { description: draft.description }),
  }
}

/** Local changes show at once and are saved shortly after. Only touched fields are held back, so words that arrive
 *  from the engine in the meantime are not overwritten. */
function useDraft(clip: ClipDetail) {
  const key = `/clips/${clip.id}`
  const [draft, setDraft] = useState<Draft>({})
  const [state, setState] = useState<SaveState>("idle")
  const waiting = useRef<Draft>({})
  const timer = useRef(0)

  const save = useCallback(async () => {
    window.clearTimeout(timer.current)
    const sent = waiting.current
    const now = queryClient.getQueryData<ClipDetail>([key])
    if (!now || !Object.keys(sent).length) return true
    setState("saving")
    const json = body(now, sent)
    try {
      const saved = await api<ClipDetail>(key, {
        method: "PATCH",
        json,
        // outlives a window that is being closed; browsers allow it up to 64 KB
        keepalive: new Blob([JSON.stringify(json)]).size < 60_000,
      })
      queryClient.setQueryData<ClipDetail>(
        [key],
        (c) => c && { ...c, ...saved }
      )
      if (waiting.current === sent) {
        waiting.current = {}
        setDraft({})
      }
      setState("idle")
      return true
    } catch (e) {
      setState("failed")
      toast.error(errorText(e))
      return false
    }
  }, [key])

  const change = (part: Draft) => {
    const next = {
      ...waiting.current,
      ...part,
      ...(part.edit && { edit: { ...waiting.current.edit, ...part.edit } }),
    }
    waiting.current = next
    setDraft(next)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(save, SAVE_AFTER)
  }
  useEffect(() => {
    const now = () => void save()
    window.addEventListener("pagehide", now)
    return () => {
      window.removeEventListener("pagehide", now)
      now()
    }
  }, [save])
  return {
    edit: { ...clip.edit, ...draft.edit },
    title: draft.title ?? clip.title,
    description:
      draft.description !== undefined
        ? draft.description
        : (clip.description ?? null),
    change,
    save,
    state,
  }
}

export function EditorPage({ id }: { id: string }) {
  const { data: clip, error } = useQuery(get<ClipDetail>(`/clips/${id}`))
  const { data: profile } = useQuery(get<Profile>("/profile"))
  if (error)
    return (
      <p className="mx-auto max-w-6xl px-4 py-16 text-destructive">
        {errorText(error)}
      </p>
    )
  if (!clip || !profile)
    return (
      <Skeleton className="mx-auto mt-14 aspect-[9/16] h-[70svh] rounded-xl" />
    )
  if (!clip.ready) {
    const fetching = lastTask(clip.tasks, "fetch")
    return (
      <div className="mx-auto max-w-xl px-4 py-16">
        <Link
          href={`/yayin/${clip.stream_id}`}
          className={cn(buttonVariants({ variant: "ghost" }), "mb-4 -ml-3")}
        >
          <ArrowLeft /> {t("back")}
        </Link>
        {clip.emptied && !active(fetching) ? (
          <FetchAgain id={id} />
        ) : (
          fetching && (
            <TaskStatus
              task={fetching}
              onRetry={() => api(`/clips/${id}/fetch`, { method: "POST" })}
            />
          )
        )}
      </div>
    )
  }
  return <Editor key={id} clip={clip} profile={profile} />
}

function Editor({ clip, profile }: { clip: ClipDetail; profile: Profile }) {
  useLocale()
  const [, go] = useLocation()
  const { data: stream } = useQuery(
    get<StreamDetail>(`/streams/${clip.stream_id}`)
  )
  const video = useRef<HTMLVideoElement>(null)
  const finished = useRef<HTMLVideoElement>(null)
  const { edit, title, description, change, save, state } = useDraft(clip)
  const [tab, setTab] = useState("opening")
  const { start, end, cuts } = edit
  const parts = useMemo(
    () => keptParts({ start, end, cuts }),
    [start, end, cuts]
  )
  const [muted, setMuted] = useMuted()
  const [result, setResult] = useState(false)
  const [playing, setPlaying] = useState(false)
  const set = (part: Partial<Edit>) => change({ edit: part })
  const length = clip.src_length ?? edit.end
  const rendering = lastTask(clip.tasks, "render")
  const speech = lastTask(clip.tasks, "transcribe")
  const layout = edit.layout === "cam" && !edit.cam ? "blur" : edit.layout
  const style = edit.style ?? profile.style
  const opening = edit.hook_style ?? profile.hook
  const ideas = openings(edit, clip.censored, profile.language).filter(
    (idea) => idea !== edit.hook
  )
  const censoring = edit.censor ?? profile.censor
  const fresh = clip.output?.revision === clip.revision
  const showResult = result && !!clip.output

  // opened to be edited: the words are needed now
  const asked = useRef(false)
  useEffect(() => {
    if (clip.transcribed || speech || asked.current) return
    asked.current = true
    api(`/clips/${clip.id}/transcribe`, { method: "POST" }).catch((e) =>
      toast.error(errorText(e))
    )
  }, [clip.id, clip.transcribed, speech])

  const toggle = useCallback(() => {
    const v = finished.current ?? video.current
    if (!v) return
    if (v.paused) void v.play()
    else v.pause()
  }, [])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement
      if (
        e.code !== "Space" ||
        el.closest("input, textarea, button, a, [role]")
      )
        return
      e.preventDefault()
      toggle()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [toggle])

  const seek = (to: number) => seekTo(video, to)
  const render = async () => {
    if (!(await save())) return
    try {
      await api(`/clips/${clip.id}/render`, { method: "POST" })
      setResult(false)
    } catch (e) {
      toast.error(errorText(e))
    }
  }

  const saveProfile = async (change: Parameters<typeof saveParts>[0]) => {
    try {
      await saveParts(change)
      queryClient.invalidateQueries({ queryKey: [`/clips/${clip.id}`] })
      return true
    } catch (e) {
      toast.error(errorText(e))
      return false
    }
  }
  const copy = async () => {
    if (!(await save())) return
    try {
      const other = await api<Clip>(`/clips/${clip.id}/copy`, {
        method: "POST",
      })
      toast.success(t("copied", { n: other.version ?? 2 }))
      go(`/klip/${other.id}`)
    } catch (e) {
      toast.error(errorText(e))
    }
  }

  return (
    <div className="flex flex-col max-lg:gap-3 lg:h-svh own-window:lg:h-full">
      <header className="flex min-h-14 flex-wrap items-center gap-x-1 gap-y-2 px-3 py-2 drag own-window:sticky own-window:top-0 own-window:z-30 own-window:bg-background own-window:pr-36">
        <Link
          href={`/yayin/${clip.stream_id}`}
          className={cn(
            buttonVariants({ variant: "ghost", size: "icon" }),
            "lg:hidden"
          )}
          aria-label={t("back")}
          title={t("back")}
        >
          <ArrowLeft />
        </Link>
        <Breadcrumbs
          className="pl-1 max-lg:hidden"
          trail={[
            { href: "/yayinlar", label: t("streams") },
            {
              href: `/yayin/${clip.stream_id}`,
              label: stream?.title || t("asStream"),
            },
          ]}
        />
        <input
          aria-label={t("title")}
          title={t("title")}
          className="field-sizing-content h-9 max-w-80 min-w-32 rounded-lg bg-transparent px-2 font-medium transition-colors outline-none placeholder:text-muted-foreground hover:bg-card focus:bg-card focus-visible:ring-3 focus-visible:ring-ring/50"
          maxLength={100}
          placeholder={t("titlePlaceholder")}
          value={title}
          onChange={(e) => change({ title: e.target.value })}
        />
        <span
          className={cn(
            "px-2 text-sm text-muted-foreground",
            state === "failed" && "text-destructive"
          )}
          role="status"
        >
          {t(
            state === "saving"
              ? "saving"
              : state === "failed"
                ? "notSaved"
                : "saved"
          )}
        </span>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <Button variant="ghost" onClick={copy}>
            <Copy /> {t("copyClip")}
          </Button>
          {clip.output && !active(rendering) && (
            <>
              <Button
                variant="ghost"
                onClick={() => {
                  video.current?.pause()
                  setResult(!showResult)
                }}
              >
                {showResult ? <Pencil /> : <Play />}
                {t(showResult ? "showEdit" : "showResult")}
              </Button>
              <a
                href={`/api/clips/${clip.id}/output?download=1`}
                onClick={() => setTab("share")} // the upload page asks for these next
                className={buttonVariants({
                  variant: fresh ? "default" : "secondary",
                })}
              >
                <Download /> {t("download")}
              </a>
            </>
          )}
          <Button
            variant={fresh ? "secondary" : "default"}
            disabled={active(rendering)}
            onClick={render}
          >
            <Clapperboard /> {t(clip.output ? "renderAgain" : "render")}
          </Button>
        </div>
      </header>

      <div className="min-h-0 flex-1 gap-3 px-3 max-lg:contents lg:grid lg:grid-cols-[minmax(0,1fr)_25rem]">
        <div className="grid h-[62svh] min-h-0 place-items-center rounded-xl bg-card p-3 max-lg:mx-3 lg:h-auto">
          <div className="relative aspect-[9/16] h-full max-h-[calc(62svh-1.5rem)] max-w-full overflow-hidden rounded-lg bg-black stage-morph lg:max-h-[calc(100svh-15.5rem)]">
            {showResult && (
              <ResultPlayer
                video={finished}
                src={`/api/clips/${clip.id}/output?v=${clip.output!.at}`}
                length={clip.output!.duration}
                onToggle={toggle}
              />
            )}
            <div className={cn("size-full", showResult && "hidden")}>
              <Player
                video={video}
                parts={parts}
                playing={playing}
                muted={muted}
                onToggle={toggle}
                onMuted={setMuted}
              >
                <Stage
                  video={video}
                  clip={clip}
                  edit={edit}
                  profile={profile}
                  muted={muted}
                  onPlaying={setPlaying}
                  onToggle={toggle}
                />
              </Player>
            </div>
          </div>
        </div>

        <div className="flex min-h-0 flex-col rounded-xl bg-card max-lg:order-1 max-lg:mx-3 max-lg:mb-6">
          <Tabs
            value={tab}
            onValueChange={setTab}
            className="min-h-0 flex-1 gap-0"
          >
            <TabsList className="w-full px-2 pt-2 group-data-horizontal/tabs:h-17">
              {(
                [
                  ["opening", "openingTab", Sparkles],
                  ["captions", "captions", Captions],
                  ["style", "style", Palette],
                  ["frame", "frame", Crop],
                  ["trim", "trim", Scissors],
                  ["share", "share", Share2],
                ] as const
              ).map(([value, label, Icon]) => (
                <TabsTrigger
                  key={value}
                  value={value}
                  className="flex-col gap-1.5 px-1 text-xs"
                >
                  <Icon className="size-5" />
                  {t(label)}
                </TabsTrigger>
              ))}
            </TabsList>
            <TabsContent value="trim" className={cn(PANEL, "space-y-6")}>
              <Trim
                edit={edit}
                length={length}
                onChange={set}
                onSeek={seek}
                now={() => video.current?.currentTime ?? 0}
              />
            </TabsContent>
            <TabsContent value="share" className={PANEL}>
              <Share
                clip={clip}
                edit={edit}
                profile={profile}
                title={title}
                text={description}
                onTitle={(title) => change({ title })}
                onText={(description) => change({ description })}
                onSave={save}
                now={() => video.current?.currentTime ?? 0}
              />
            </TabsContent>
            <TabsContent value="opening" className={PANEL}>
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label htmlFor="hook">{t("hook")}</Label>
                  <Switch
                    aria-label={t("hook")}
                    checked={edit.hook_on !== false}
                    onCheckedChange={(hook_on) => set({ hook_on })}
                  />
                </div>
                <Textarea
                  id="hook"
                  rows={2}
                  maxLength={80}
                  className="min-h-0 resize-none"
                  placeholder={t("hookPlaceholder")}
                  aria-describedby="hook-hint"
                  value={edit.hook}
                  onFocus={() => {
                    video.current?.pause()
                    seek(edit.start)
                  }}
                  onChange={(e) =>
                    set({
                      hook: e.target.value.split("\n").slice(0, 2).join("\n"),
                    })
                  }
                />
                <p id="hook-hint" className="text-muted-foreground">
                  {t("hookHint")}
                </p>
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
                        onClick={() => {
                          video.current?.pause()
                          seek(edit.start)
                          set({ hook: idea, hook_on: true })
                        }}
                      >
                        {idea.replace("\n", " ")}
                      </Button>
                    ))}
                  </div>
                )}
                <OpeningStyleMenu
                  style={opening}
                  accent={profile.accent}
                  y={opening.y ?? HOOK_Y[layout]}
                  silent={edit.hook_on === false || !edit.hook.trim()}
                  ownSound={profile.own_sound}
                  own={!!edit.hook_style}
                  onChange={(hook_style) => {
                    video.current?.pause()
                    seek(edit.start)
                    set({ hook_style })
                    if (hook_style.enter !== opening.enter)
                      void video.current?.play() // a movement has to be seen
                  }}
                  onReset={() => set({ hook_style: null })}
                  onDefault={async () => {
                    if (await saveProfile(() => ({ hook: opening }))) {
                      set({ hook_style: null })
                      toast.success(t("styleSaved"))
                    }
                  }}
                />
              </div>
            </TabsContent>
            <TabsContent value="captions" className={PANEL}>
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <Label htmlFor="captions">{t("captions")}</Label>
                  <Switch
                    id="captions"
                    checked={edit.captions}
                    onCheckedChange={(captions) => set({ captions })}
                  />
                </div>
                {speech && (active(speech) || speech.state === "failed") ? (
                  <TaskStatus
                    task={speech}
                    onRetry={() =>
                      api(`/clips/${clip.id}/transcribe`, { method: "POST" })
                    }
                  />
                ) : !clip.transcribed ? (
                  <div className="space-y-3">
                    <p className="text-muted-foreground">
                      {t("captionsLater")}
                    </p>
                    <Button
                      variant="secondary"
                      onClick={() =>
                        api(`/clips/${clip.id}/transcribe`, {
                          method: "POST",
                        }).catch((e) => toast.error(errorText(e)))
                      }
                    >
                      {t("transcribe")}
                    </Button>
                  </div>
                ) : edit.words.length ? (
                  <>
                    <Words
                      edit={edit}
                      censoring={censoring}
                      censored={clip.censored}
                      onChange={set}
                      onSeek={(to) => {
                        video.current?.pause()
                        seek(to)
                      }}
                      onLearn={async (heard, write) => {
                        try {
                          const saved = await api<Profile>(
                            "/profile/dictionary",
                            { method: "POST", json: { heard, write } }
                          )
                          queryClient.setQueryData(["/profile"], saved)
                          toast.success(t("learned", { w: write }))
                        } catch (e) {
                          toast.error(errorText(e))
                        }
                      }}
                      onBan={async (word) => {
                        const banned = plain(word)
                        const done = await saveProfile((now) => ({
                          censor_words: [
                            ...new Set([...now.censor_words, banned]),
                          ],
                        }))
                        if (done) toast.success(t("banned", { w: banned }))
                      }}
                    />
                    <HearAgain clip={clip} />
                    <div className="flex items-center justify-between gap-4 border-t pt-4">
                      <div>
                        <Label htmlFor="clip-censor">{t("clipCensor")}</Label>
                        <p className="mt-1 text-muted-foreground">
                          {t("clipCensorHint")}{" "}
                          <Link
                            href="/ayarlar/altyazi"
                            className="text-foreground underline underline-offset-4"
                          >
                            {t("editList")}
                          </Link>
                        </p>
                      </div>
                      <Switch
                        id="clip-censor"
                        checked={censoring}
                        onCheckedChange={(censor) => set({ censor })}
                      />
                    </div>
                  </>
                ) : (
                  <p className="text-muted-foreground">{t("noSpeech")}</p>
                )}
              </div>
            </TabsContent>
            <TabsContent value="style" className={cn(PANEL, "space-y-5")}>
              <Presets
                presets={profile.presets}
                style={style}
                hook={opening}
                accent={profile.accent}
                onUse={(p) => set({ style: p.style, hook_style: p.hook })}
              />
              <CaptionStyleMenu
                style={style}
                accent={profile.accent}
                y={style.y ?? SUB_Y[layout]}
                own={!!edit.style}
                onChange={(style) => set({ style })}
                onReset={() => set({ style: null })}
                onDefault={async () => {
                  if (await saveProfile(() => ({ style }))) {
                    set({ style: null })
                    toast.success(t("styleSaved"))
                  }
                }}
              />
            </TabsContent>
            <TabsContent value="frame" className={cn(PANEL, "space-y-6")}>
              <Frame video={video} clip={clip} edit={edit} onChange={set} />
            </TabsContent>
          </Tabs>

          <Appear show={!!rendering && rendering.state !== "done"}>
            {rendering && (
              <TaskStatus
                className="border-t px-4 py-3"
                task={rendering}
                onRetry={render}
              />
            )}
          </Appear>
          <Appear
            show={!!clip.output && (!rendering || rendering.state === "done")}
          >
            {clip.output && (
              <p className="border-t px-4 py-3 text-sm text-muted-foreground tabular-nums">
                {fresh
                  ? `${t("readyVideo")} · ${precise(clip.output.duration)} · ${(clip.output.size / 1e6).toFixed(1)} MB`
                  : t("outdated")}
              </p>
            )}
          </Appear>
        </div>
      </div>

      <section
        aria-label={t("trim")}
        className={cn(
          "px-3 pt-2 pb-4 transition-opacity",
          showResult && "pointer-events-none opacity-40"
        )}
        inert={showResult}
      >
        <div className="flex flex-wrap items-center gap-2 pb-3">
          <Button
            size="icon"
            variant="secondary"
            onClick={toggle}
            aria-label={t(playing ? "pause" : "play")}
          >
            {playing ? (
              <Pause className="fill-current" />
            ) : (
              <Play className="fill-current" />
            )}
          </Button>
          <Position video={video} edit={edit} />
          <CutTools
            edit={edit}
            onChange={set}
            now={() => video.current?.currentTime ?? 0}
          />
        </div>
        <Timeline
          src={`/api/clips/${clip.id}/video`}
          video={video}
          edit={edit}
          length={length}
          onChange={set}
          onSeek={seek}
        />
      </section>
    </div>
  )
}

/** Once more through the speech model, for example after choosing a bigger one. */
function HearAgain({ clip }: { clip: ClipDetail }) {
  return (
    <AlertDialog>
      <AlertDialogTrigger render={<Button variant="secondary" />}>
        <RotateCcw /> {t("hearAgain")}
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t("hearAgainTitle")}</AlertDialogTitle>
          <AlertDialogDescription>{t("hearAgainText")}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>{t("cancel")}</AlertDialogCancel>
          <AlertDialogAction
            onClick={() =>
              api(`/clips/${clip.id}/transcribe`, { method: "POST" }).catch(
                (e) => toast.error(errorText(e))
              )
            }
          >
            {t("hearAgain")}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

/** Where playback is inside the clip. Written straight to the DOM: it changes every frame. */
function Position({
  video,
  edit,
}: {
  video: RefObject<HTMLVideoElement | null>
  edit: Edit
}) {
  const text = useRef<HTMLSpanElement>(null)
  const latest = useRef(edit)
  useEffect(() => {
    latest.current = edit
  }, [edit])
  useEffect(() => {
    let frame = 0
    const loop = () => {
      const at = outputTime(
        video.current?.currentTime ?? 0,
        keptParts(latest.current)
      )
      if (text.current)
        text.current.textContent = `${precise(at)} / ${precise(keptLength(latest.current))}`
      frame = requestAnimationFrame(loop)
    }
    loop()
    return () => cancelAnimationFrame(frame)
  }, [video])
  return (
    <span
      ref={text}
      className="mr-auto px-1 text-sm text-muted-foreground tabular-nums"
    />
  )
}

/** Cuts next to the film, where the playhead is. */
function CutTools({
  edit,
  onChange,
  now,
}: {
  edit: Edit
  onChange: (part: Partial<Edit>) => void
  now: () => number
}) {
  const round = (v: number) => Math.round(v * 10) / 10
  const duration = keptLength(edit)
  const cuts = edit.cuts ?? []
  const quiet = pauses(edit)
  const withoutPauses = [...cuts, ...quiet]
  const left = keptLength({ ...edit, cuts: withoutPauses })
  return (
    <>
      {quiet.length > 0 && (
        <Button
          variant="ghost"
          title={t("cutPausesHint")}
          disabled={left < 3 || withoutPauses.length > MOST_CUTS}
          onClick={() => onChange({ cuts: withoutPauses })}
        >
          {t("cutPauses", { s: (duration - left).toFixed(1) })}
        </Button>
      )}
      <Button
        variant="secondary"
        title={t("cutsHint")}
        disabled={duration < 3 + CUT || cuts.length >= MOST_CUTS}
        onClick={() => {
          const from = Math.min(Math.max(now(), edit.start), edit.end - CUT)
          onChange({ cuts: [...cuts, [round(from), round(from + CUT)]] })
        }}
      >
        <Scissors /> {t("addCut")}
      </Button>
    </>
  )
}

function Trim({
  edit,
  length,
  onChange,
  onSeek,
  now,
}: {
  edit: Edit
  length: number
  onChange: (part: Partial<Edit>) => void
  onSeek: (to: number) => void
  now: () => number
}) {
  const round = (v: number) => Math.round(v * 10) / 10
  const max = Math.floor(length * 10) / 10
  const setStart = (v: number) =>
    onChange({ start: round(Math.min(Math.max(0, v), edit.end - 3)) })
  const setEnd = (v: number) =>
    onChange({ end: round(Math.max(Math.min(max, v), edit.start + 3)) })
  const duration = keptLength(edit)
  const cuts = edit.cuts ?? []
  return (
    <>
      <dl className="space-y-1">
        {(
          [
            ["clipStart", edit.start, setStart],
            ["clipEnd", edit.end, setEnd],
          ] as const
        ).map(([label, value, apply]) => (
          <div key={label} className="flex h-10 items-center gap-3">
            <dt className="flex-1">{t(label)}</dt>
            <dd className="tabular-nums">{precise(value)}</dd>
            <Button variant="secondary" size="sm" onClick={() => apply(now())}>
              {t("setHere")}
            </Button>
          </div>
        ))}
        <div className="flex h-10 items-center gap-3">
          <dt className="flex-1">{t("length")}</dt>
          <dd className="font-medium tabular-nums">{precise(duration)}</dd>
        </div>
      </dl>
      <div className="space-y-3 border-t pt-5">
        <div className="flex min-h-9 items-center justify-between gap-4">
          <p className="font-medium">{t("cuts")}</p>
          {cuts.length > 1 && (
            <Button variant="ghost" onClick={() => onChange({ cuts: [] })}>
              {t("uncutAll")}
            </Button>
          )}
        </div>
        {!cuts.length && (
          <p className="text-muted-foreground">{t("cutsHint")}</p>
        )}
        {cuts.map(([from, to], i) => (
          <div key={i} className="space-y-1 rounded-lg bg-secondary px-3 py-2">
            <div className="flex items-center justify-between">
              <span className="tabular-nums">
                {precise(from)} – {precise(to)}
              </span>
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label={t("uncut")}
                title={t("uncut")}
                onClick={() =>
                  onChange({ cuts: cuts.filter((_, j) => j !== i) })
                }
              >
                <X />
              </Button>
            </div>
            <Slider
              aria-label={t("cuts")}
              className="py-3"
              min={Math.min(edit.start, from)}
              max={Math.max(edit.end, to)}
              step={0.1}
              minStepsBetweenValues={1}
              value={[from, to]}
              onValueChange={(value) => {
                const [a, b] = (value as number[]).map(round)
                const next = cuts.map((c, j): [number, number] =>
                  j === i ? [a, b] : c
                )
                if (keptLength({ ...edit, cuts: next }) < 3) return
                onSeek(a !== from ? a : b)
                onChange({ cuts: next })
              }}
            />
          </div>
        ))}
      </div>
      {duration > 60 && (
        <p className="text-muted-foreground">{t("longClip")}</p>
      )}
    </>
  )
}

function Frame({
  video,
  clip,
  edit,
  onChange,
}: {
  video: RefObject<HTMLVideoElement | null>
  clip: ClipDetail
  edit: Edit
  onChange: (part: Partial<Edit>) => void
}) {
  const hide = edit.hide ?? []
  return (
    <>
      <fieldset>
        <legend className="mb-3 font-medium">{t("layout")}</legend>
        <Tiles
          label={t("layout")}
          value={edit.layout}
          options={LAYOUTS.map((layout) => ({
            value: layout,
            label: t(`layout_${layout}`),
            icon: <LayoutIcon layout={layout} />,
          }))}
          onPick={(layout) =>
            onChange({
              layout,
              ...(layout === "cam" &&
                !edit.cam && { cam: clip.cam ?? DEFAULT_CAM }),
            })
          }
        />
      </fieldset>
      {edit.layout === "cam" && (
        <div className="space-y-2">
          <div className="flex h-8 items-center justify-between">
            <span className="font-medium">{t("camBox")}</span>
            {clip.cam && String(clip.cam) !== String(edit.cam) && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onChange({ cam: clip.cam })}
              >
                {t("camAuto")}
              </Button>
            )}
          </div>
          <Boxes
            video={video}
            boxes={[edit.cam ?? DEFAULT_CAM]}
            label={t("camBox")}
            ratio={1080 / 608}
            min={[160, 90]}
            onChange={(_, cam) => onChange({ cam })}
          />
          <p className="text-muted-foreground">
            {t(clip.cam ? "camHint" : "camMissing")}
          </p>
        </div>
      )}
      {edit.layout !== "blur" && (
        <div className="space-y-3">
          <span className="font-medium">{t("gameX")}</span>
          <Slider
            aria-label={t("gameX")}
            className="py-2"
            min={0}
            max={1}
            step={0.01}
            value={[edit.game_x]}
            onValueChange={(v) => onChange({ game_x: (v as number[])[0] })}
          />
        </div>
      )}
      <div className="space-y-3">
        <span className="font-medium">{t("light")}</span>
        <Slider
          aria-label={t("light")}
          className="py-2"
          min={0}
          max={1}
          step={0.05}
          value={[edit.light ?? 0]}
          onValueChange={(v) => onChange({ light: (v as number[])[0] })}
        />
        <p className="text-muted-foreground">{t("lightHint")}</p>
      </div>
      <div className="space-y-3 border-t pt-5">
        <div className="flex min-h-9 items-center justify-between gap-4">
          <p className="font-medium">{t("hide")}</p>
          <Button
            variant="secondary"
            disabled={hide.length >= 5}
            onClick={() => {
              const [x, y, w, h] = NEW_HIDE
              const down = (hide.length - 2) * 210 // not exactly over the last one
              onChange({ hide: [...hide, [x, y + down, w, h]] })
            }}
          >
            <Plus /> {t("hideAdd")}
          </Button>
        </div>
        <p className="text-muted-foreground">
          {t(hide.length ? "hideMove" : "hideHint")}
        </p>
        {hide.length > 0 && (
          <>
            <Boxes
              video={video}
              boxes={hide}
              label={t("hideBox")}
              min={[64, 36]}
              onChange={(i, box) =>
                onChange({ hide: hide.map((b, j) => (j === i ? box : b)) })
              }
            />
            <ul className="flex flex-wrap gap-2">
              {hide.map((_, i) => (
                <li key={i}>
                  <Button
                    size="sm"
                    variant="secondary"
                    aria-label={t("hideRemove", { n: i + 1 })}
                    title={t("hideRemove", { n: i + 1 })}
                    onClick={() =>
                      onChange({ hide: hide.filter((_, j) => j !== i) })
                    }
                  >
                    {t("hideBox")} {i + 1} <X />
                  </Button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </>
  )
}

function LayoutIcon({ layout }: { layout: Layout }) {
  return (
    <span
      className="flex h-14 w-8 flex-col justify-center overflow-hidden rounded-[5px] bg-muted"
      aria-hidden
    >
      {layout === "cam" && <span className="h-[32%] w-full bg-foreground/80" />}
      {layout === "cam" && (
        <span className="mt-px w-full flex-1 bg-muted-foreground/60" />
      )}
      {layout === "blur" && (
        <span className="h-[32%] w-full bg-foreground/80" />
      )}
      {layout === "fill" && <span className="size-full bg-foreground/80" />}
    </span>
  )
}
