import { useMutation } from "@tanstack/react-query"
import { LoaderCircle, Play } from "lucide-react"
import { toast } from "sonner"
import { useLocation } from "wouter"

import { Button } from "@/components/ui/button"
import { api, queryClient, type Stream } from "@/lib/api"
import { errorText, t } from "@/lib/i18n"

/** The stream that comes with ClipChaser. Only offered while there is no other. */
export function SampleButton({
  variant = "secondary",
}: {
  variant?: "secondary" | "ghost"
}) {
  const [, go] = useLocation()
  const sample = useMutation({
    mutationFn: () => api<Stream>("/sample", { method: "POST" }),
    onSuccess: (stream) => {
      queryClient.invalidateQueries({ queryKey: ["/streams"] })
      go(`/yayin/${stream.id}`)
    },
    onError: (e) => toast.error(errorText(e)),
  })
  return (
    <Button
      variant={variant}
      disabled={sample.isPending}
      onClick={() => sample.mutate()}
    >
      {sample.isPending ? <LoaderCircle className="animate-spin" /> : <Play />}
      {t("trySample")}
    </Button>
  )
}
