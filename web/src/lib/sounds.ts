import type { Edit, HookStyle, Profile } from "./api"

const player = new Audio()

function load(style: HookStyle, own: number | null) {
  const src = `/api/sounds/${style.sound}?v=${own ?? 0}`
  if (!player.src.endsWith(src)) player.src = src
}

export async function playSound(style: HookStyle, own: number | null) {
  if (style.sound === "none") return
  load(style, own)
  player.volume = Math.min(1, style.volume)
  player.currentTime = 0
  await player.play()
}

export function stopSound() {
  player.pause()
}

/** The sound this clip opens with. As in the finished video, it comes with the opening text. */
export function openingSound(edit: Edit, profile: Profile) {
  if (edit.hook_on === false || !edit.hook.trim()) return null
  const style = edit.hook_style ?? profile.hook
  if (style.sound === "none") return null
  load(style, profile.own_sound) // so it starts in time
  return style
}

let gain: GainNode | undefined

/** The tone over a censored word. */
export function setBeep(on: boolean) {
  if (!gain) {
    if (!on) return
    const context = new AudioContext()
    const tone = context.createOscillator()
    tone.frequency.value = 1000
    gain = context.createGain()
    gain.gain.value = 0
    tone.connect(gain).connect(context.destination)
    tone.start()
  }
  gain.gain.value = on ? 0.16 : 0 // as loud as in render.py
}
