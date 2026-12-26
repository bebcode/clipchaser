import {
  Clapperboard,
  Film,
  House,
  Settings,
  type LucideIcon,
} from "lucide-react"
import { useEffect, useState } from "react"
import { Link } from "wouter"

import { t, type Key } from "@/lib/i18n"
import { cn } from "@/lib/utils"

const PAGES: {
  href: string
  label: Key
  icon: LucideIcon
  /** the pages that belong to it */
  holds: RegExp
}[] = [
  { href: "/", label: "home", icon: House, holds: /^\/$/ },
  {
    href: "/yayinlar",
    label: "streams",
    icon: Clapperboard,
    holds: /^\/yayin(lar)?(\/|$)/,
  },
  {
    href: "/videolar",
    label: "videos",
    icon: Film,
    holds: /^\/videolar(\/|$)/,
  },
  {
    href: "/ayarlar",
    label: "settings",
    icon: Settings,
    holds: /^\/ayarlar(\/|$)/,
  },
]

/** The bar gets smaller at DOWN and larger at UP. In our own window that moves the page by 8 px, so they lie apart. */
const DOWN = 24
const UP = 4

function useScrolled() {
  const [scrolled, setScrolled] = useState(false)
  useEffect(() => {
    const look = () => {
      // in our own window the page scrolls, not the document
      const y = Math.max(
        document.documentElement.scrollTop,
        document.querySelector("main")?.scrollTop ?? 0
      )
      setScrolled((before) => y > (before ? UP : DOWN))
    }
    look()
    const how = { capture: true, passive: true } // scrolling does not bubble
    document.addEventListener("scroll", look, how)
    return () => document.removeEventListener("scroll", look, how)
  }, [])
  return scrolled
}

/** Stays on top of every page and gets smaller once the page scrolls. The editor has a bar of its own. */
export function SiteHeader({ path }: { path: string }) {
  const small = useScrolled()
  const at = PAGES.findIndex((p) => p.holds.test(path))
  return (
    // keeps its height in a browser, so that the page under it does not jump
    <header
      data-small={small || undefined}
      className="group/bar site-header pointer-events-none sticky top-0 z-40 h-16 shrink-0 own-window:h-auto"
    >
      <div className="pointer-events-auto h-16 border-b border-transparent transition-[height,background-color,border-color] duration-250 ease-(--ease) drag group-data-small/bar:h-12 group-data-small/bar:border-border group-data-small/bar:bg-background/90 group-data-small/bar:backdrop-blur-md own-window:h-14 own-window:group-data-small/bar:h-12">
        <div className="mx-auto grid h-full max-w-6xl grid-cols-[1fr_auto_1fr] items-center gap-2 px-4 max-sm:grid-cols-1 max-sm:justify-items-center own-window:max-w-none own-window:max-sm:pr-34">
          <Link
            href="/"
            aria-label="ClipChaser"
            // on a phone the menu needs the room, and its first page is the same one
            className="flex origin-left items-center gap-2 justify-self-start rounded-md font-semibold transition-[scale] duration-250 ease-(--ease) outline-none group-data-small/bar:scale-88 focus-visible:ring-3 focus-visible:ring-ring/50 max-sm:hidden"
          >
            <img src="/icon.svg" alt="" className="size-7" />
            <span>ClipChaser</span>
          </Link>
          <nav
            aria-label={t("menu")}
            className="relative isolate grid grid-cols-4 rounded-xl bg-card p-1 transition-[scale] duration-250 ease-(--ease) group-data-small/bar:scale-88"
          >
            {/* slides to the open page */}
            <span
              aria-hidden
              className={cn(
                "absolute inset-y-1 left-1 -z-10 w-[calc((100%-0.5rem)/4)] rounded-lg bg-accent transition-[translate,opacity] duration-250 ease-(--ease)",
                at < 0 && "opacity-0"
              )}
              style={{ translate: `${Math.max(at, 0) * 100}%` }}
            />
            {PAGES.map(({ href, label, icon: Icon }, i) => (
              <Link
                key={href}
                href={href}
                aria-current={i === at ? "page" : undefined}
                className="flex h-9 items-center justify-center gap-2 rounded-lg px-4 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current=page]:text-foreground max-sm:px-1.5"
              >
                <Icon aria-hidden className="size-4 max-sm:hidden" />
                {t(label)}
              </Link>
            ))}
          </nav>
        </div>
      </div>
    </header>
  )
}
