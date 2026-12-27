import { QueryClient } from "@tanstack/react-query"

export type Box = [number, number, number, number]
export type Layout = "cam" | "blur" | "fill"
export type Look =
  | "plain"
  | "soft"
  | "line"
  | "pop"
  | "slam"
  | "fill"
  | "type"
  | "neon"
  | "box"
  | "panel"
export type CaptionStyle = {
  look: Look
  font: string
  size: number
  words: number
  y: number | null
  colour: string | null
  text: string
  capitals: boolean
  outline: number
  outline_colour: string
  /** how long the movements take, and how far they go; 1 is as designed */
  pace: number
  strength: number
  /** seconds a line stays after its last word */
  hold: number
  /** seconds later, or earlier when negative */
  shift: number
}
export type OpeningSound =
  "none" | "whoosh" | "slam" | "boom" | "pop" | "notify" | "own"
export type Entrance = "pop" | "slide" | "fade" | "none"
export type HookStyle = {
  look: "box" | "outline"
  size: number
  y: number | null
  seconds: number
  colour: string | null
  font: string
  enter: Entrance
  pace: number
  flash: boolean
  sound: OpeningSound
  volume: number
}
export type Word = {
  text: string
  start: number
  end: number
  /** the streamer's own decision; otherwise the word lists decide */
  censor?: boolean | null
}
export type Caption = {
  start: number
  end: number
  size: number
  words: Word[]
}

export type Edit = {
  start: number
  end: number
  hook: string
  hook_on?: boolean
  /** null or missing: as in the profile */
  hook_style?: HookStyle | null
  layout: Layout
  cam: Box | null
  game_x: number
  /** parts of the stream that nobody should read */
  hide?: Box[]
  /** 0 to 1: how much dark scenes are brightened */
  light?: number
  captions: boolean
  words: Word[]
  /** null or missing: as in the profile */
  style?: CaptionStyle | null
  censor?: boolean | null
  cuts?: [number, number][]
}

export type Task = {
  id: string
  kind: "scan" | "fetch" | "transcribe" | "check" | "render"
  stream_id: string
  clip_id: string | null
  state: "queued" | "running" | "done" | "failed" | "cancelled"
  progress: number
  message: string
  error: string
}

/** What the check found in a clip, and where: seconds of its footage. */
export type Problem = {
  kind:
    "swear" | "gap" | "unsure" | "quiet" | "foreign" | "page" | "dark" | "once"
  at: number[]
}

export type Reason = "dull" | "rights" | "cut"

export type Preset = { name: string; style: CaptionStyle; hook: HookStyle }

/** One line of the dictionary. `heard` empty: a name. */
export type Fix = { write: string; heard: string }

export type Font = {
  id: string
  name: string
  own: boolean
  em: number
  baseline: number
  wide: number
}

export type Model = {
  id: string
  size: number
  here: boolean
  /** null: not being downloaded */
  progress: number | null
  failed: boolean
}

export type Clip = {
  id: string
  stream_id: string
  start: number
  end: number
  score: number | null
  chat: string[]
  state: "new" | "kept" | "rejected"
  /** why it was rejected, when the streamer said so */
  reason?: Reason | null
  title: string
  /** null or missing: written by the panel */
  description?: string | null
  /** share of the chatters who laughed */
  laughter?: number
  /** found in what was said, not in chat */
  heard?: boolean
  /** looks like television, a film or someone else's video */
  foreign?: boolean
  /** null or missing: not checked yet */
  problems?: Problem[] | null
  /** kept by ClipChaser, because the check found nothing */
  auto?: boolean
  /** 2 and up: the same moment, edited in another way */
  version?: number
  ready: boolean
  /** its video was deleted to make room */
  emptied?: boolean
  transcribed: boolean
  src_length?: number
  cam: Box | null
  edit: Edit
  revision: number
  /** what the streamer chose for the cover; null in it: ClipChaser chooses */
  cover?: Cover | null
  /** when the cover was made */
  cover_at?: number | null
  shared_at?: number | null
  output: {
    at: number
    size: number
    duration: number
    revision: number
  } | null
}

/** A finished video, for the page that shows those of every stream. */
export type Video = Pick<
  Clip,
  "id" | "stream_id" | "start" | "title" | "revision" | "cover_at"
> & {
  output: NonNullable<Clip["output"]>
  /** the title of its stream */
  stream: string
  /** when the streamer marked it as put online */
  shared_at: number | null
}

export type Cover = {
  text: string | null
  /** a portrait of the streamer, "clip": from the webcam, "none" */
  face: string | null
  /** second of the source */
  at: number | null
  /** second of the source, for the webcam picture */
  look: number | null
  kind: "split" | "card" | "close" | "front" | "scene" | null
  colour: string | null
  /** middle of the words, 0 to 1 down the cover */
  y: number | null
}

export type ClipDetail = Clip & {
  captions: Caption[]
  censored: number[]
  tasks: Task[]
}

export type Stream = {
  id: string
  platform: "kick" | "twitch" | "file"
  url: string
  title: string
  channel: string
  started: number
  duration: number
  created: number
  hype: number[]
  /** clip whose picture stands for the stream */
  cover: string | null
  clips: number
  kept: number
  rendered: number
  scan: Task | null
  /** the one that comes with ClipChaser */
  sample?: boolean
}

export type Follow = { channel: string } | null
export type Storage = {
  streams: { id: string; title: string; size: number }[]
  /** what deleting the videos of rejected clips gives back */
  rejected: number
}

export type StreamDetail = Stream & { items: Clip[]; tasks: Task[] }
export type ChannelVideo = {
  url: string
  title: string
  started: number
  duration: number
}

export type Profile = {
  name: string
  handle: string
  accent: string
  style: CaptionStyle
  language: string
  watermark: boolean
  outro: boolean
  outro_text: string
  hook: HookStyle
  /** ends every description */
  share_text: string
  own_sound: number | null
  model: string
  presets: Preset[]
  dictionary: Fix[]
  listen: boolean
  /** prepare the clips in which the check finds nothing */
  auto: boolean
  censor: boolean
  censor_words: string[]
  censor_allowed: string[]
  censor_builtin: Record<string, string[]>
  clip_count: number | null
  agreed: boolean
  auto_update: boolean
  startup_asked: boolean
  /** the language of the notifications; empty: none */
  notify: string
  avatar: number | null
}

export type Health = {
  version: string
  ytdlp: string
  device: string
  free: number
  data: string
  can_notify: boolean
  /** Windows can open it with the computer, and does */
  can_start: boolean
  starts: boolean
  can_move: boolean
}

/** What would happen with a folder that was chosen for the data. */
export type Plan = {
  target: string
  /** it has streams already: they are opened, nothing is moved */
  there: boolean
  need: number
  free: number
}

export type Version = {
  current: string
  /** null: this is the newest one */
  newest: string | null
  page: string
  /** from the Microsoft Store, which updates everything */
  store: boolean
  /** installed by the setup program: ClipChaser can renew itself */
  own: boolean
  /** and there is a version that it can take */
  one_click: boolean
  /** null: nothing is being prepared */
  progress: number | null
  /** fetched and tried out: it only has to be installed */
  ready: boolean
  /** ClipChaser closes as soon as it is ready */
  wanted: boolean
  error: string | null
  /** what the setup could not install, as an error code */
  parts: string | null
  fixing: boolean
  /** said only once */
  tell: { updated?: string; error?: string; fixed?: boolean } | null
}

/** The message is a code that i18n turns into text. */
export class ApiError extends Error {}

/** For an answer without a code of its own: only 422 is about what was sent. */
const codeOf = (status: number) =>
  status === 422 ? "invalid" : status >= 502 ? "offline" : "unexpected"

export async function api<T>(
  path: string,
  init?: RequestInit & { json?: unknown }
): Promise<T> {
  const { json, ...rest } = init ?? {}
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      ...rest,
      ...(json !== undefined && {
        body: JSON.stringify(json),
        headers: { "Content-Type": "application/json" },
      }),
    })
  } catch {
    throw new ApiError("offline")
  }
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    throw new ApiError(
      typeof detail === "string" ? detail : codeOf(response.status)
    )
  }
  return data as T
}

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 30_000, retry: 1, refetchOnWindowFocus: false },
  },
})

export const get = <T>(path: string) => ({
  queryKey: [path],
  queryFn: () => api<T>(path),
})

export function active(task: Task | null | undefined) {
  return task?.state === "queued" || task?.state === "running"
}

/** The newest task of a kind for a clip. */
export function lastTask(tasks: Task[], kind: Task["kind"], clip?: string) {
  return tasks.findLast(
    (t) => t.kind === kind && (clip === undefined || t.clip_id === clip)
  )
}

/** Upload with progress, which fetch cannot report. */
export function upload(
  file: File,
  onProgress: (part: number) => void,
  signal: AbortSignal
) {
  return new Promise<Stream>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open("PUT", `/api/uploads?name=${encodeURIComponent(file.name)}`)
    xhr.upload.onprogress = (e) => onProgress(e.loaded / e.total)
    xhr.onerror = () => reject(new ApiError("offline"))
    xhr.onabort = () => reject(new ApiError("cancelled"))
    xhr.onload = () => {
      let data = null
      try {
        data = JSON.parse(xhr.responseText)
      } catch {
        // an error page, not an answer of the engine
      }
      if (xhr.status < 300 && data) resolve(data)
      else
        reject(
          new ApiError(
            typeof data?.detail === "string" ? data.detail : codeOf(xhr.status)
          )
        )
    }
    signal.addEventListener("abort", () => xhr.abort())
    xhr.send(file)
  })
}

/** Change a part of the profile. What another page or tab saved in the meantime stays. */
export async function saveProfile(change: (now: Profile) => Partial<Profile>) {
  const now = await api<Profile>("/profile")
  const saved = await api<Profile>("/profile", {
    method: "PUT",
    json: { ...now, ...change(now) },
  })
  queryClient.setQueryData(["/profile"], saved)
  return saved
}
