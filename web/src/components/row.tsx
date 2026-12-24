import type { LucideIcon } from "lucide-react"
import type { ReactNode } from "react"

import { Label } from "@/components/ui/label"

/** One line of a card: icon, what it is, and its control. */
export function Row({
  icon: Icon,
  label,
  hint,
  id,
  children,
}: {
  icon: LucideIcon
  label: string
  hint?: string
  id?: string
  children?: ReactNode
}) {
  return (
    <div className="flex min-h-15 flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-3">
      <span
        aria-hidden
        className="-mr-2 grid size-9 shrink-0 place-items-center rounded-lg bg-secondary"
      >
        <Icon className="size-4.5" />
      </span>
      <div className="min-w-32 flex-1">
        <Label htmlFor={id}>{label}</Label>
        {hint && (
          <p className="mt-1 text-sm wrap-anywhere text-muted-foreground">
            {hint}
          </p>
        )}
      </div>
      {children}
    </div>
  )
}
