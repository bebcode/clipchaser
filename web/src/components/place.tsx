import { useMutation, useQuery } from "@tanstack/react-query"
import { FolderOpen, LoaderCircle } from "lucide-react"
import { useEffect, useState } from "react"
import { toast } from "sonner"

import { ErrorNote, toastError } from "@/components/error-note"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api, get, type Health, type Plan } from "@/lib/api"
import { size } from "@/lib/format"
import { t, useLocale } from "@/lib/i18n"

const post = <T,>(path: string, json?: unknown) =>
  api<T>(path, { method: "POST", ...(json !== undefined && { json }) })

/** Moves everything to another folder or disk. The engine starts again from there; this page stays and finds it. */
export function PlaceButton() {
  const locale = useLocale()
  const [open, setOpen] = useState(false)
  const [path, setPath] = useState("")
  const look = useMutation({
    mutationFn: (path: string) => post<Plan>("/place/look", { path }),
  })
  const pick = useMutation({
    mutationFn: () => post<{ path: string }>("/place/pick"),
    onSuccess: ({ path }) => {
      if (!path) return
      setPath(path)
      look.mutate(path)
    },
  })
  const move = useMutation({
    mutationFn: () => post("/place", { path }),
  })
  const plan = look.data
  const moving = move.isSuccess
  const { data: state } = useQuery({
    ...get<{ progress: number | null; error: string }>("/place"),
    enabled: moving,
    staleTime: 0,
    refetchInterval: ({ state }) => (state.data?.error ? false : 500),
  })
  const { data: health } = useQuery({
    ...get<Health>("/health"),
    refetchInterval: ({ state }) =>
      moving && state.data?.data !== plan?.target ? 1000 : false,
  })
  const failed = moving && state?.error
  const arrived = moving && !!plan && health?.data === plan.target
  const { reset } = move
  useEffect(() => {
    if (!arrived) return
    toast.success(t("placeDone"))
  }, [arrived])
  useEffect(() => {
    if (!failed) return
    toastError(failed)
    reset()
  }, [failed, reset])
  const error = pick.error ?? look.error ?? move.error
  const busy = move.isPending || moving
  return (
    <>
      <Button
        variant="secondary"
        onClick={() => {
          for (const old of [pick, look, move]) old.reset()
          setPath("")
          setOpen(true)
        }}
      >
        {t("placeChange")}
      </Button>
      <AlertDialog
        open={open && !arrived}
        onOpenChange={(o) => !busy && setOpen(o)}
      >
        <AlertDialogContent className="sm:max-w-md!">
          <AlertDialogHeader>
            <AlertDialogTitle>{t("placeTitle")}</AlertDialogTitle>
            <AlertDialogDescription>{t("placeText")}</AlertDialogDescription>
          </AlertDialogHeader>
          <form
            id="place"
            onSubmit={(e) => {
              e.preventDefault()
              if (path.trim()) look.mutate(path)
            }}
          >
            <Label htmlFor="place-path">{t("placeFolder")}</Label>
            <div className="mt-2 flex gap-2">
              <Input
                id="place-path"
                className="min-w-0 flex-1"
                value={path}
                disabled={busy}
                spellCheck={false}
                autoComplete="off"
                aria-invalid={!!error || undefined}
                onChange={(e) => {
                  setPath(e.target.value)
                  look.reset() // it was about another folder
                }}
              />
              <Button
                type="button"
                variant="secondary"
                disabled={busy || pick.isPending}
                onClick={() => pick.mutate()}
              >
                {pick.isPending ? (
                  <LoaderCircle className="animate-spin" />
                ) : (
                  <FolderOpen />
                )}
                {t("placePick")}
              </Button>
            </div>
          </form>
          <div role="status" className="min-h-10 text-sm wrap-anywhere">
            {error ? (
              <p className="text-destructive">
                <ErrorNote error={error} />
              </p>
            ) : busy ? (
              <p>
                {state?.progress != null && state.progress < 1
                  ? t("placeMoving", {
                      p: t("percent", { n: Math.round(state.progress * 100) }),
                    })
                  : t("placeReopens")}
              </p>
            ) : (
              plan && (
                <p className="text-muted-foreground">
                  {plan.there
                    ? t("placeThere", { d: plan.target })
                    : t("placePlan", {
                        d: plan.target,
                        s: size(plan.need, locale),
                      })}
                </p>
              )
            )}
          </div>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={busy}>{t("cancel")}</AlertDialogCancel>
            {plan ? (
              <Button disabled={busy} onClick={() => move.mutate()}>
                {busy && <LoaderCircle className="animate-spin" />}
                {t(plan.there ? "placeOpen" : "placeMove")}
              </Button>
            ) : (
              <Button
                type="submit"
                form="place"
                disabled={!path.trim() || look.isPending}
              >
                {t("placeNext")}
              </Button>
            )}
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
