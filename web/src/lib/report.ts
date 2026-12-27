import { useSyncExternalStore } from "react"

type Opened = { error?: unknown }

let opened: Opened | null = null
const listeners = new Set<() => void>()

function set(next: Opened | null) {
  opened = next
  listeners.forEach((l) => l())
}

/** Opens the report from anywhere. With an error, its code and cause are in it already. */
export const openReport = (error?: unknown) => set({ error })
export const closeReport = () => set(null)

export const useReport = () =>
  useSyncExternalStore(
    (l) => {
      listeners.add(l)
      return () => listeners.delete(l)
    },
    () => opened
  )
