import { errorKey, t, type Key } from "./i18n"

/**
 * The number of every error. People send it to us, so a number keeps its meaning: never use one again for something else.
 * 1xx: the stream and its site, 2xx: videos and files, 3xx: this computer, 4xx: setup and updates, 9xx: ClipChaser itself.
 * 401 to 405 are also in ClipChaser.bat and clipchaser.iss. The list for people is docs/hata-kodlari.md.
 */
export const CODES: Record<string, number> = {
  bad_link: 101,
  bad_channel: 102,
  channel_not_found: 103,
  not_found: 104,
  expired: 105,
  subscribers_only: 106,
  no_address: 107,
  not_playable: 108,
  chat_unavailable: 109,
  unreachable: 110,
  refused: 111,
  connection: 112,
  unreadable: 201,
  no_audio: 202,
  bad_file: 203,
  bad_image: 204,
  too_large: 205,
  clip_length: 206,
  not_ready: 207,
  video_failed: 208,
  cover: 209,
  no_face: 210,
  bad_font: 211,
  bad_sound: 212,
  no_model: 213,
  model_in_use: 214,
  model_failed: 215,
  disk_full: 301,
  moving: 302,
  place_missing: 303,
  place_same: 304,
  place_inside: 305,
  place_taken: 306,
  place_fixed: 307,
  place_failed: 308,
  no_picker: 309,
  busy: 310,
  setup_connection: 401,
  setup_disk: 402,
  setup_locked: 403,
  setup_unknown: 404,
  setup_gpu: 405,
  no_news: 411,
  update_download: 412,
  update_file: 413,
  update_trial: 414,
  update_install: 415,
  update_waits: 416,
  update_unknown: 417,
  downloader_failed: 418,
  offline: 901,
  unexpected: 902,
  invalid: 903,
  gone: 904,
  forbidden: 905,
  page_failed: 906,
}

/** The text already says all there is to do: another link, another file, another folder. No report helps with these. */
const OWN_WORK = new Set([
  "bad_link",
  "bad_channel",
  "channel_not_found",
  "subscribers_only",
  "not_playable",
  "no_audio",
  "bad_file",
  "bad_image",
  "too_large",
  "clip_length",
  "not_ready",
  "no_face",
  "bad_font",
  "bad_sound",
  "model_in_use",
  "disk_full",
  "moving",
  "place_missing",
  "place_same",
  "place_inside",
  "place_taken",
  "place_fixed",
  "busy",
  "update_waits",
])

/** What to show for an error of the engine or of the page. A text that nobody wrote for people becomes "unexpected". */
export function describe(error: unknown) {
  const raw = error instanceof Error ? error.message : String(error)
  const name = raw in CODES ? raw : "unexpected"
  return {
    name,
    code: `CC-${CODES[name]}`,
    text: t(errorKey(name) as Key),
    canReport: !OWN_WORK.has(name),
    detail: raw === name ? "" : raw,
  }
}
