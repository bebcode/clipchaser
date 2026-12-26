import { useMutation } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { ApiError, queryClient, saveProfile, type Profile } from "@/lib/api"
import { errorText } from "@/lib/i18n"

/** Puts a saved profile in place, and what depends on it: captions follow the language and the censor list. */
export function putProfile(saved: Profile) {
  queryClient.setQueryData(["/profile"], saved)
  queryClient.invalidateQueries({
    predicate: (q) => String(q.queryKey[0]).startsWith("/clips/"),
  })
}

/** The profile while it is being changed. A change shows at once and is saved shortly after. */
export function useProfileForm(profile: Profile | undefined) {
  const [typed, setTyped] = useState<Partial<Profile>>({})
  // what was changed and is not saved yet; only this is sent, the rest may have changed elsewhere
  const changed = useRef<Partial<Profile>>({})
  const timer = useRef<number>(undefined)
  const save = useMutation({
    mutationFn: async () => {
      const change = changed.current
      changed.current = {}
      try {
        return await saveProfile(() => change)
      } catch (e) {
        // goes along with the next change, unless the engine will never take it
        if (!(e instanceof ApiError && e.message === "invalid"))
          changed.current = { ...change, ...changed.current }
        throw e
      }
    },
    scope: { id: "profile" }, // one after the other
    onSuccess: putProfile,
    onError: (e) => toast.error(errorText(e)),
  })
  const { mutate } = save
  const set = <K extends keyof Profile>(key: K, value: Profile[K]) => {
    setTyped((now) => ({ ...now, [key]: value }))
    changed.current = { ...changed.current, [key]: value }
    clearTimeout(timer.current)
    timer.current = window.setTimeout(mutate, 500)
  }
  useEffect(
    () => () => {
      clearTimeout(timer.current)
      if (Object.keys(changed.current).length) mutate()
    },
    [mutate]
  )
  return {
    form: profile && { ...profile, ...typed },
    set,
    state: save.isPending
      ? ("saving" as const)
      : save.isSuccess
        ? ("saved" as const)
        : ("autoSave" as const),
  }
}

/** What a section of the settings needs to show and change the profile. */
export type ProfileFields = {
  form: Profile
  set: ReturnType<typeof useProfileForm>["set"]
}
