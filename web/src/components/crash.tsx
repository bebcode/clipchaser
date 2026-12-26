import { Component, type ReactNode } from "react"

import { ErrorNote } from "@/components/error-note"
import { Button } from "@/components/ui/button"
import { t } from "@/lib/i18n"

/** A page that breaks says so. The menu and the other pages go on. */
export class Crash extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div className="px-4 py-16 text-center">
        <p role="alert">
          <ErrorNote error="page_failed" />
        </p>
        <Button className="mt-4" onClick={() => location.reload()}>
          {t("reload")}
        </Button>
      </div>
    )
  }
}
