import { useCallback, useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { api, queryClient, type ClipDetail, type Edit } from "@/lib/api"
import { errorText } from "@/lib/i18n"

type Draft = {
  edit?: Partial<Edit>
  title?: string
  description?: string | null
}
type SaveState = "idle" | "saving" | "failed"
const SAVE_AFTER = 450

function body(clip: ClipDetail, draft: Draft) {
  return {
    ...(draft.edit && { edit: { ...clip.edit, ...draft.edit } }),
    ...(draft.title !== undefined && { title: draft.title }),
    ...(draft.description !== undefined && { description: draft.description }),
  }
}

/** Local changes show at once and are saved shortly after. Only touched fields are held back, so words that arrive
 *  from the engine in the meantime are not overwritten. */
export function useDraft(clip: ClipDetail) {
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
