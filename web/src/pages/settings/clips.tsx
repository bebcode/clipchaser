import { Card, Row, SwitchRow } from "@/components/row"
import { Input } from "@/components/ui/input"
import { t } from "@/lib/i18n"
import type { ProfileFields } from "@/lib/profile-form"

/** How moments are found, and what happens with them. */
export function ClipSettings({ form, set }: ProfileFields) {
  return (
    <Card>
      <Row label={t("clipCount")} hint={t("clipCountHint")} id="count">
        <Input
          id="count"
          type="number"
          min={1}
          max={20}
          placeholder={t("auto")}
          className="w-20 text-right tabular-nums"
          value={form.clip_count ?? ""}
          onChange={(e) =>
            set(
              "clip_count",
              e.target.value
                ? Math.min(20, Math.max(1, Math.round(Number(e.target.value))))
                : null
            )
          }
        />
      </Row>
      <SwitchRow
        id="listen"
        label={t("listen")}
        hint={t("listenHint")}
        checked={form.listen}
        onChange={(on) => set("listen", on)}
      />
      <SwitchRow
        id="auto"
        label={t("autoKeep")}
        hint={t(form.auto && !form.listen ? "autoKeepNeeds" : "autoKeepHint")}
        checked={form.auto}
        onChange={(on) => set("auto", on)}
      />
    </Card>
  )
}
