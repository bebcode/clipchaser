import { useMutation, useQuery } from "@tanstack/react-query"
import { Trash2 } from "lucide-react"
import { toast } from "sonner"
import { Link } from "wouter"

import { PlaceButton } from "@/components/place"
import { Card, Row } from "@/components/row"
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
import { api, get, queryClient, type Health, type Storage } from "@/lib/api"
import { gigabytes, size } from "@/lib/format"
import { errorText, t, useLocale } from "@/lib/i18n"

/** Where everything is, how much of it there is, and what leaves this computer. */
export function StorageSettings() {
  const locale = useLocale()
  const { data } = useQuery(get<Health>("/health"))
  const folder = useMutation({
    mutationFn: () => api("/folder", { method: "POST" }),
    onError: (e) => toast.error(errorText(e)),
  })
  return (
    <>
      <Card>
        <Row label={t("folder")} hint={data?.data}>
          <div className="flex items-center gap-2">
            <Button variant="secondary" onClick={() => folder.mutate()}>
              {t("openFolder")}
            </Button>
            {data?.can_move && <PlaceButton />}
          </div>
        </Row>
        <Row label={t("storage")}>
          <span className="text-sm text-muted-foreground tabular-nums">
            {data && gigabytes(data.free, locale)}
          </span>
        </Row>
        <StorageUse />
      </Card>
      <Card title={t("privacy")}>
        <Row label={t("stays")} hint={t("staysHint")} />
        <Row label={t("connects")} hint={t("connectsHint")} />
        <Row label={t("deletes")} hint={t("deletesHint")} />
      </Card>
    </>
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
    <Row label={t("used")}>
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
