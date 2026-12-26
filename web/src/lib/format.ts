export function clock(seconds: number) {
  const s = Math.max(0, Math.round(seconds))
  const mm = String(Math.floor(s / 60) % 60)
  const ss = String(s % 60).padStart(2, "0")
  return s >= 3600
    ? `${Math.floor(s / 3600)}:${mm.padStart(2, "0")}:${ss}`
    : `${mm}:${ss}`
}

/** Minutes until all clips of a Kick stream are there. Measured, see docs/design.md; Kick's chat sets the pace. */
export function kickMinutes(seconds: number) {
  return Math.round(0.5 + (seconds / 3600) * 4.1)
}

export function precise(seconds: number) {
  const tenths = Math.round(seconds * 10) // first, or 59.96 would read 0:60.0
  return `${Math.floor(tenths / 600)}:${((tenths % 600) / 10).toFixed(1).padStart(4, "0")}`
}

export function day(unix: number, locale: string) {
  return new Date(unix * 1000).toLocaleDateString(locale, {
    day: "numeric",
    month: "long",
  })
}

export function gigabytes(bytes: number, locale: string) {
  return `${(bytes / 1e9).toLocaleString(locale, { maximumFractionDigits: 0 })} GB`
}

export function size(bytes: number, locale: string) {
  return bytes < 1e9
    ? `${Math.ceil(bytes / 1e6).toLocaleString(locale)} MB`
    : `${(bytes / 1e9).toLocaleString(locale, { maximumFractionDigits: 1 })} GB`
}
