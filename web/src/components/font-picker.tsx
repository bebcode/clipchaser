import { useMutation, useQuery } from "@tanstack/react-query"
import { Trash2, Upload } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Tiles } from "@/components/ui/tiles"
import { api, get, queryClient, type Font } from "@/lib/api"
import { fontOf, loadFonts } from "@/lib/fonts"
import { errorText, t } from "@/lib/i18n"

const refresh = () => queryClient.invalidateQueries({ queryKey: ["/fonts"] })

/** The fonts that come with ClipChaser and the streamer's own files, each shown in itself. */
export function FontPicker({
  value,
  onChange,
}: {
  value: string
  onChange: (font: string) => void
}) {
  const { data: fonts = [] } = useQuery(get<Font[]>("/fonts"))
  const [, setLoaded] = useState(0)
  const file = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (fonts.length) void loadFonts(fonts).then(() => setLoaded((n) => n + 1))
  }, [fonts])
  const add = useMutation({
    mutationFn: (font: File) =>
      api<{ id: string }>("/fonts", { method: "POST", body: font }),
    onSuccess: async ({ id }) => {
      await refresh()
      onChange(id)
    },
    onError: (e) => toast.error(errorText(e)),
  })
  const remove = useMutation({
    mutationFn: (id: string) => api(`/fonts/${id}`, { method: "DELETE" }),
    onSuccess: async () => {
      onChange("black")
      await refresh()
    },
    onError: (e) => toast.error(errorText(e)),
  })
  const chosen = fonts.find((f) => f.id === value)
  return (
    <div className="space-y-2">
      <Tiles
        label={t("font")}
        value={chosen ? value : "black"}
        options={[
          ...fonts.map((font) => ({
            value: font.id,
            label: font.id === "bold" ? `${font.name} Bold` : font.name,
            icon: (
              <span
                aria-hidden
                className="text-2xl leading-none"
                style={{ fontFamily: `"${fontOf(font.id).family}"` }}
              >
                Ağ
              </span>
            ),
          })),
          { value: "upload", label: t("addFont"), icon: <Upload /> },
        ]}
        onPick={(id) =>
          id === "upload" ? file.current?.click() : onChange(id)
        }
      />
      {chosen?.own && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          disabled={remove.isPending}
          onClick={() => remove.mutate(chosen.id)}
        >
          <Trash2 /> {t("removeFont")}
        </Button>
      )}
      <input
        ref={file}
        type="file"
        accept=".ttf,.otf"
        hidden
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) add.mutate(f)
          e.target.value = ""
        }}
      />
    </div>
  )
}
