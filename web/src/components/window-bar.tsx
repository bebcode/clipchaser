import { Copy, Minus, Square, X, type LucideIcon } from "lucide-react"
import { useEffect, useState } from "react"

import { t, type Key } from "@/lib/i18n"
import { cn } from "@/lib/utils"

/** Our own window on Windows (engine/clipchaser/window.py) listens here. A browser tab has no such thing. */
const host = (
  window as { chrome?: { webview?: { postMessage(word: string): void } } }
).chrome?.webview

// before the first paint: index.css and `own-window:` classes go by it
if (host) document.documentElement.dataset.window = "own"

const full = () =>
  outerWidth >= screen.availWidth && outerHeight >= screen.availHeight

/** The page has the title bar's place, so it draws the window's buttons. They stay above every dialog. */
export function WindowBar() {
  const [maximized, setMaximized] = useState(full)
  useEffect(() => {
    const look = () => setMaximized(full())
    addEventListener("resize", look)
    return () => removeEventListener("resize", look)
  }, [])
  if (!host) return null
  const button = (word: string, label: Key, Icon: LucideIcon) => (
    <button
      type="button"
      tabIndex={-1} // like every title bar: Alt+F4 and Win+arrows are the keys for it
      aria-label={t(label)}
      title={t(label)}
      onClick={() => host.postMessage(word)}
      className={cn(
        "grid size-9 place-items-center rounded-lg text-muted-foreground transition-colors duration-150 hover:bg-secondary hover:text-foreground active:bg-secondary/70",
        word === "close" &&
          "hover:bg-destructive hover:text-background active:bg-destructive/80"
      )}
    >
      <Icon className={Icon === X ? "size-4.5" : "size-4"} />
    </button>
  )
  return (
    <div className="window-bar pointer-events-auto fixed inset-x-0 top-0 z-60 h-0">
      {!maximized && (
        <div
          className="absolute inset-x-0 top-0 h-1 cursor-ns-resize no-drag"
          onPointerDown={() => host.postMessage("resize")}
        />
      )}
      <div className="absolute top-2.5 right-2.5 flex gap-0.5 no-drag">
        {button("minimize", "minimize", Minus)}
        {button(
          "maximize",
          maximized ? "restore" : "maximize",
          maximized ? Copy : Square
        )}
        {button("close", "closeWindow", X)}
      </div>
    </div>
  )
}
