import { useId, type ReactNode } from "react"

import { cn } from "@/lib/utils"

/** A choice that shows what it does: a picture or icon with one word under it. */
export function Tiles<T extends string>({
  label,
  value,
  options,
  onPick,
  onAgain,
  className,
}: {
  /** for screen readers; the visible heading is the caller's */
  label: string
  value: T
  options: { value: T; label: string; icon: ReactNode }[]
  onPick: (value: T) => void
  /** the chosen one was clicked once more */
  onAgain?: () => void
  className?: string
}) {
  const name = useId()
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cn("grid grid-cols-3 gap-2", className)}
    >
      {options.map((o) => (
        <label
          key={o.value}
          className="flex min-h-18 cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-transparent bg-secondary/60 px-1.5 py-2.5 text-center text-muted-foreground transition-[background-color,border-color,color,scale] duration-150 ease-(--ease) hover:bg-secondary hover:text-foreground active:scale-[0.97] has-checked:border-foreground/70 has-checked:bg-secondary has-checked:text-foreground has-focus-visible:ring-3 has-focus-visible:ring-ring/50 [&_svg]:size-5"
        >
          <input
            type="radio"
            name={name}
            className="sr-only"
            checked={value === o.value}
            onChange={() => onPick(o.value)}
            onClick={() => value === o.value && onAgain?.()}
          />
          {o.icon}
          <span className="text-xs leading-tight">{o.label}</span>
        </label>
      ))}
    </div>
  )
}
