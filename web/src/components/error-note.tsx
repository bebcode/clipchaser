import { toast } from "sonner"

import { describe } from "@/lib/errors"
import { t } from "@/lib/i18n"
import { openReport } from "@/lib/report"

/** Every error in a line of text: what happened and what to do, its code, and the report where that can help. */
export function ErrorNote({ error }: { error: unknown }) {
  const { text, code, canReport } = describe(error)
  return (
    <>
      {text}{" "}
      <span className="whitespace-nowrap text-muted-foreground tabular-nums">
        {code}
        {canReport && (
          <>
            {" · "}
            <button
              type="button"
              className="underline underline-offset-4 hover:text-foreground"
              onClick={() => openReport(error)}
            >
              {t("report")}
            </button>
          </>
        )}
      </span>
    </>
  )
}

/** The same for an error that belongs to no place on the page. It stays long enough to be read. */
export function toastError(error: unknown) {
  const { name, text, code, canReport } = describe(error)
  toast.error(text, {
    id: name, // the same error twice is one message
    description: code,
    duration: 10_000,
    action: canReport
      ? { label: t("report"), onClick: () => openReport(error) }
      : undefined,
  })
}
