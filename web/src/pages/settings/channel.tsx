import { useMutation } from "@tanstack/react-query"
import { useRef } from "react"
import { toast } from "sonner"

import { Card, Row } from "@/components/row"
import { Button } from "@/components/ui/button"
import { Colour } from "@/components/ui/colour"
import { Input } from "@/components/ui/input"
import { api, type Profile } from "@/lib/api"
import { errorText, t } from "@/lib/i18n"
import { putProfile, type ProfileFields } from "@/lib/profile-form"

export function ChannelSettings({ form, set }: ProfileFields) {
  return (
    <Card>
      <Row label={t("channelName")} id="name">
        <Input
          id="name"
          className="w-56"
          maxLength={40}
          value={form.name}
          onChange={(e) => set("name", e.target.value)}
        />
      </Row>
      <Row label={t("handle")} id="handle">
        <Input
          id="handle"
          className="w-56"
          maxLength={40}
          placeholder="@"
          value={form.handle}
          onChange={(e) => set("handle", e.target.value)}
        />
      </Row>
      <Row label={t("avatar")}>
        <Avatar version={form.avatar} />
      </Row>
      <Row label={t("accent")} hint={t("accentHint")} id="accent">
        <Colour
          id="accent"
          value={form.accent}
          onChange={(v) => set("accent", v)}
        />
      </Row>
    </Card>
  )
}

function Avatar({ version }: { version: number | null }) {
  const picker = useRef<HTMLInputElement>(null)
  const avatar = useMutation({
    mutationFn: (file: File | null) =>
      api<Profile>(
        "/profile/avatar",
        file ? { method: "PUT", body: file } : { method: "DELETE" }
      ),
    onSuccess: putProfile,
    onError: (e) => toast.error(errorText(e)),
  })
  return (
    <div className="flex items-center gap-2">
      {version && (
        <img
          src={`/api/profile/avatar?v=${version}`}
          alt=""
          className="size-9 rounded-full"
        />
      )}
      <Button
        variant="secondary"
        disabled={avatar.isPending}
        onClick={() => picker.current?.click()}
      >
        {t("upload")}
      </Button>
      {version && (
        <Button
          variant="ghost"
          disabled={avatar.isPending}
          onClick={() => avatar.mutate(null)}
        >
          {t("remove")}
        </Button>
      )}
      <input
        ref={picker}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        hidden
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) avatar.mutate(f)
          e.target.value = ""
        }}
      />
    </div>
  )
}
