import { useMutation, useQuery } from "@tanstack/react-query"
import { Bell, LoaderCircle, X } from "lucide-react"
import { toast } from "sonner"

import { toastError } from "@/components/error-note"
import { Button } from "@/components/ui/button"
import { api, get, queryClient, type Follow } from "@/lib/api"
import { t } from "@/lib/i18n"

const query = get<Follow>("/follow")

/** With the link of a channel it follows that one, with null none. */
const useFollow = () =>
  useMutation({
    mutationFn: (url: string | null) =>
      url
        ? api<Follow>("/follow", { method: "PUT", json: { url } })
        : api<Follow>("/follow", { method: "DELETE" }),
    onSuccess: (now) => {
      queryClient.setQueryData(query.queryKey, now ?? null)
      if (now) toast.success(t("followOn"))
    },
    onError: toastError,
  })

export function FollowButton({ url }: { url: string }) {
  const follow = useFollow()
  return (
    <Button
      variant="secondary"
      title={t("followHint")}
      disabled={follow.isPending}
      onClick={() => follow.mutate(url)}
    >
      {follow.isPending ? <LoaderCircle className="animate-spin" /> : <Bell />}
      {t("follow")}
    </Button>
  )
}

/** Which channel is followed, and the way out of it. */
export function Following() {
  const { data } = useQuery(query)
  const follow = useFollow()
  if (!data) return null
  return (
    <p
      className="flex h-9 items-center gap-1 text-sm text-muted-foreground"
      title={t("followHint")}
    >
      <Bell aria-hidden className="mr-1 size-4" />
      {t("following", { c: data.channel })}
      <Button
        variant="ghost"
        size="icon-sm"
        aria-label={t("unfollow")}
        title={t("unfollow")}
        disabled={follow.isPending}
        onClick={() => follow.mutate(null)}
      >
        <X />
      </Button>
    </p>
  )
}
