import type { LucideIcon } from "lucide-react"
import type { ReactNode } from "react"

import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"

/** Rows that belong together, with or without a heading. */
export function Card({
  title,
  children,
}: {
  title?: string
  children: ReactNode
}) {
  return (
    <section>
      {title && <h3 className="mb-2 font-medium">{title}</h3>}
      <div className="divide-y rounded-xl bg-card">{children}</div>
    </section>
  )
}

type RowProps = {
  icon?: LucideIcon
  label: string
  hint?: string
  id?: string
}

/** One line of a card: what it is, and its control. */
export function Row({
  icon: Icon,
  label,
  hint,
  id,
  children,
}: RowProps & { children?: ReactNode }) {
  return (
    <div className="flex min-h-15 flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-3">
      {Icon && (
        <span
          aria-hidden
          className="-mr-2 grid size-9 shrink-0 place-items-center rounded-lg bg-secondary"
        >
          <Icon className="size-4.5" />
        </span>
      )}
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

export function SwitchRow({
  id,
  checked,
  disabled,
  onChange,
  ...row
}: RowProps & {
  id: string
  checked: boolean
  disabled?: boolean
  onChange: (on: boolean) => void
}) {
  return (
    <Row id={id} {...row}>
      <Switch
        id={id}
        checked={checked}
        disabled={disabled}
        onCheckedChange={onChange}
      />
    </Row>
  )
}
