import { RotateCw, X } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { ErrorNote } from "@/components/error-note"
import { Button } from "@/components/ui/button"
import { active, api, type Task } from "@/lib/api"
import { t, type Key } from "@/lib/i18n"
import { cn } from "@/lib/utils"

/** Minutes left, from how fast the bar has moved since this page started watching. */
function useMinutesLeft(task: Task) {
  const from = useRef<{ id: string; at: number; progress: number } | null>(null)
  const [left, setLeft] = useState<number | null>(null)
  const { id, progress, state } = task
  useEffect(() => {
    if (state !== "running" || progress <= 0) return
    if (from.current?.id !== id || progress < from.current.progress)
      from.current = { id, at: Date.now(), progress }
    const moved = progress - from.current.progress
    const spent = (Date.now() - from.current.at) / 60_000
    setLeft(
      spent > 0.15 && moved > 0.005 ? ((1 - progress) * spent) / moved : null
    )
  }, [id, progress, state])
  return left
}

export function TaskStatus({
  task,
  onRetry,
  className,
}: {
  task: Task
  onRetry?: () => void
  className?: string
}) {
  const left = useMinutesLeft(task)
  if (task.state === "done") return null
  const running = active(task)
  const stage = `stage_${task.message}` as Key
  const text =
    task.state === "failed" ? (
      <ErrorNote error={task.error} />
    ) : task.state === "cancelled" ? (
      t(task.kind === "scan" ? "scanCancelled" : "taskCancelled")
    ) : task.state === "queued" ? (
      t("queued")
    ) : task.message ? (
      t(stage)
    ) : (
      t("working")
    )
  return (
    <div className={cn("space-y-2 text-sm", className)} role="status">
      <div className="flex min-h-8 flex-wrap items-center gap-x-3 gap-y-2">
        <p
          className={cn(
            "min-w-40 flex-1",
            task.state === "failed" && "text-destructive"
          )}
        >
          {text}
          {left !== null && left >= 1 && (
            <span className="text-muted-foreground">
              {" "}
              · {t("minutesLeft", { n: Math.ceil(left) })}
            </span>
          )}
        </p>
        {running && (
          <span className="text-muted-foreground tabular-nums">
            {t("percent", { n: Math.round(task.progress * 100) })}
          </span>
        )}
        {running && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => api(`/tasks/${task.id}/cancel`, { method: "POST" })}
          >
            <X /> {t("stop")}
          </Button>
        )}
        {!running && onRetry && (
          <Button variant="secondary" size="sm" onClick={onRetry}>
            <RotateCw />{" "}
            {task.kind === "scan" && task.progress > 0
              ? t("resume")
              : t("retry")}
          </Button>
        )}
      </div>
      {running && (
        <div className="h-1 overflow-hidden rounded-full bg-muted">
          <div
            className="h-full origin-left bg-foreground transition-transform duration-500 ease-out"
            style={{ transform: `scaleX(${Math.max(0.01, task.progress)})` }}
          />
        </div>
      )}
    </div>
  )
}
