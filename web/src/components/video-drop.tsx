import { useEffect, useState } from "react"

import { t } from "@/lib/i18n"
import { cn } from "@/lib/utils"

/** A video can be dropped anywhere on the page. */
export function VideoDrop({
  disabled,
  onDrop,
}: {
  disabled: boolean
  onDrop: (file: File) => void
}) {
  const [over, setOver] = useState(false)
  useEffect(() => {
    const files = (e: DragEvent) => e.dataTransfer?.types.includes("Files")
    const enter = (e: DragEvent) => {
      if (!files(e)) return
      e.preventDefault()
      setOver(!disabled)
    }
    const leave = (e: DragEvent) => {
      if (!e.relatedTarget) setOver(false)
    }
    const drop = (e: DragEvent) => {
      if (!files(e)) return
      e.preventDefault()
      setOver(false)
      const file = e.dataTransfer?.files[0]
      if (file && !disabled) onDrop(file)
    }
    window.addEventListener("dragover", enter)
    window.addEventListener("dragleave", leave)
    window.addEventListener("drop", drop)
    return () => {
      window.removeEventListener("dragover", enter)
      window.removeEventListener("dragleave", leave)
      window.removeEventListener("drop", drop)
    }
  }, [disabled, onDrop])
  return (
    <div
      aria-hidden={!over}
      className={cn(
        "pointer-events-none fixed inset-3 z-50 grid place-items-center rounded-2xl border-2 border-dashed border-foreground/50 bg-background/90 text-lg font-medium transition-[opacity,scale] duration-200 ease-(--ease)",
        !over && "scale-[0.98] opacity-0"
      )}
    >
      {t("dropVideo")}
    </div>
  )
}
