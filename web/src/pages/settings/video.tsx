import { OpeningSoundPicker } from "@/components/opening-style"
import { Card, Row, SwitchRow } from "@/components/row"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { t } from "@/lib/i18n"
import type { ProfileFields } from "@/lib/profile-form"

/** What every finished video carries. */
export function VideoSettings({ form, set }: ProfileFields) {
  return (
    <>
      <Card>
        <SwitchRow
          id="watermark"
          label={t("watermark")}
          checked={form.watermark}
          onChange={(on) => set("watermark", on)}
        />
        <SwitchRow
          id="outro"
          label={t("outro")}
          hint={t("outroHint")}
          checked={form.outro}
          onChange={(on) => set("outro", on)}
        />
        {form.outro && (
          <Row label={t("outroText")} id="outro_text">
            <Input
              id="outro_text"
              className="w-56"
              maxLength={32}
              value={form.outro_text}
              onChange={(e) => set("outro_text", e.target.value)}
            />
          </Row>
        )}
        <Row label={t("shareText")} hint={t("shareTextHint")} id="share_text">
          <Textarea
            id="share_text"
            rows={3}
            maxLength={1000}
            className="w-full"
            placeholder={t("shareTextPlaceholder")}
            value={form.share_text}
            onChange={(e) => set("share_text", e.target.value)}
          />
        </Row>
      </Card>
      <Card title={t("hookSound")}>
        <div className="p-3">
          <OpeningSoundPicker
            className="sm:grid-cols-4"
            style={form.hook}
            own={form.own_sound}
            onChange={(hook) => set("hook", hook)}
          />
        </div>
      </Card>
    </>
  )
}
