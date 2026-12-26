import { ChevronRight } from "lucide-react"
import { Fragment, type ReactNode } from "react"
import { Link } from "wouter"

import { t } from "@/lib/i18n"
import { cn } from "@/lib/utils"

const WIDTH = {
  narrow: "max-w-3xl",
  medium: "max-w-4xl",
  wide: "max-w-6xl",
}

/** The frame of every page but the editor. */
export function Page({
  width = "narrow",
  children,
}: {
  width?: keyof typeof WIDTH
  children: ReactNode
}) {
  return (
    <div className={cn("mx-auto w-full px-4 pt-8 pb-16", WIDTH[width])}>
      {children}
    </div>
  )
}

export type Crumb = { href: string; label: string }

/** The pages above this one. The page itself is not in it: its title stands right behind or below. */
export function Breadcrumbs({
  trail,
  className,
}: {
  trail: Crumb[]
  className?: string
}) {
  return (
    <nav aria-label={t("breadcrumbs")} className={cn("min-w-0", className)}>
      <ol className="flex items-center gap-1 text-sm text-muted-foreground">
        {trail.map((c) => (
          <Fragment key={c.href}>
            <li className="min-w-0">
              <Link
                href={c.href}
                title={c.label}
                className="block max-w-48 truncate rounded-md py-1 transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                {c.label}
              </Link>
            </li>
            <li aria-hidden>
              <ChevronRight className="size-4" />
            </li>
          </Fragment>
        ))}
      </ol>
    </nav>
  )
}

/** Where we are, what this is, and what can be done with all of it. */
export function PageHeader({
  title,
  trail,
  meta,
  children,
}: {
  title: string
  trail?: Crumb[]
  meta?: ReactNode
  /** the actions, on the right */
  children?: ReactNode
}) {
  return (
    <header>
      {trail && <Breadcrumbs trail={trail} className="mb-1" />}
      <div className="flex flex-wrap items-start gap-2">
        <div className="mr-2 min-w-48 flex-1">
          <h1 className="text-2xl font-semibold tracking-tight text-balance break-words">
            {title}
          </h1>
          {meta && (
            <div className="mt-1 text-sm text-muted-foreground tabular-nums">
              {meta}
            </div>
          )}
        </div>
        {children}
      </div>
    </header>
  )
}
