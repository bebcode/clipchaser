import { useMutation } from "@tanstack/react-query"
import {
  ALargeSmall,
  ArrowUpFromLine,
  Bell,
  Blend,
  Bomb,
  CircleDot,
  FileMusic,
  Gauge,
  Lightbulb,
  Minus,
  MoveVertical,
  Palette,
  Timer,
  Trash2,
  Upload,
  Sparkle,
  Zap,
  Volume2,
  VolumeX,
  Wind,
} from "lucide-react"
import { useRef, type ReactNode } from "react"
import { toast } from "sonner"

import { toastError } from "@/components/error-note"
import { Group, Row, Scale } from "@/components/caption-style"
import { FontPicker } from "@/components/font-picker"
import { Button } from "@/components/ui/button"
import { Colour } from "@/components/ui/colour"
import { Switch } from "@/components/ui/switch"
import { Tiles } from "@/components/ui/tiles"
import {
  api,
  queryClient,
  type HookStyle,
  type OpeningSound,
  type Profile,
} from "@/lib/api"
import { t } from "@/lib/i18n"
import { playSound } from "@/lib/sounds"
import { fontOf } from "@/lib/fonts"
import { inkOn } from "@/lib/stage"

const SOUNDS = {
  none: VolumeX,
  whoosh: Wind,
  slam: Zap,
  boom: Bomb,
  pop: CircleDot,
  notify: Bell,
}

const ENTRANCES = {
  pop: Sparkle,
  slide: ArrowUpFromLine,
  fade: Blend,
  none: Minus,
}

function hear(style: HookStyle, own: number | null) {
  playSound(style, own).catch(() => toast.error(t("noSound")))
}

/** Which sound opens the clip, with the streamer's own file as one of the choices. */
export function OpeningSoundPicker({
  style,
  own,
  className,
  onChange,
}: {
  style: HookStyle
  own: number | null
  className?: string
  onChange: (style: HookStyle) => void
}) {
  const file = useRef<HTMLInputElement>(null)
  const choose = (sound: OpeningSound, version = own) => {
    const next = { ...style, sound }
    onChange(next)
    hear(next, version)
  }
  const upload = useMutation({
    mutationFn: (sound: File | null) =>
      api<Profile>(
        "/profile/sound",
        sound ? { method: "PUT", body: sound } : { method: "DELETE" }
      ),
    onSuccess: ({ own_sound }) => {
      queryClient.setQueryData<Profile>(
        ["/profile"],
        (p) => p && { ...p, own_sound }
      )
      choose(own_sound ? "own" : "whoosh", own_sound)
    },
    onError: toastError,
  })
  const options: {
    value: OpeningSound | "upload"
    label: string
    icon: ReactNode
  }[] = (Object.keys(SOUNDS) as (keyof typeof SOUNDS)[]).map((sound) => {
    const Icon = SOUNDS[sound]
    return { value: sound, label: t(`sound_${sound}`), icon: <Icon /> }
  })
  options.push(
    own
      ? { value: "own", label: t("sound_own"), icon: <FileMusic /> }
      : { value: "upload", label: t("ownSound"), icon: <Upload /> }
  )
  return (
    <div className="space-y-2">
      <Tiles
        label={t("hookSound")}
        className={className}
        value={style.sound}
        options={options}
        onPick={(sound) =>
          sound === "upload" ? file.current?.click() : choose(sound)
        }
        onAgain={() => hear(style, own)}
      />
      {own && style.sound === "own" && (
        <div className="flex gap-2">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={upload.isPending}
            onClick={() => file.current?.click()}
          >
            <Upload /> {t("changeSound")}
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={upload.isPending}
            onClick={() => upload.mutate(null)}
          >
            <Trash2 /> {t("removeSound")}
          </Button>
        </div>
      )}
      <input
        ref={file}
        type="file"
        accept="audio/*"
        hidden
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) upload.mutate(f)
          e.target.value = ""
        }}
      />
    </div>
  )
}

/** How the opening text looks and sounds. */
export function OpeningStyleMenu({
  style,
  accent,
  y,
  silent,
  ownSound,
  own,
  onChange,
  onReset,
  onDefault,
}: {
  style: HookStyle
  accent: string
  y: number
  /** without the text there is no sound either */
  silent: boolean
  ownSound: number | null
  /** this clip differs from the profile */
  own: boolean
  onChange: (style: HookStyle) => void
  onReset: () => void
  onDefault: () => void
}) {
  const set = (part: Partial<HookStyle>) => onChange({ ...style, ...part })
  const colour = style.colour ?? accent
  return (
    <div className="space-y-5 pt-4">
      <div className="space-y-3">
        <h3 className="font-medium">{t("hookSound")}</h3>
        <OpeningSoundPicker style={style} own={ownSound} onChange={onChange} />
        {silent && style.sound !== "none" && (
          <p className="text-muted-foreground">{t("soundNeedsText")}</p>
        )}
      </div>
      {style.sound !== "none" && (
        <Scale
          icon={Volume2}
          label={t("volume")}
          shown={t("percent", { n: Math.round(style.volume * 100) })}
          min={0.1}
          max={1.5}
          step={0.1}
          value={style.volume}
          onChange={(v) => set({ volume: Math.round(v * 10) / 10 })}
        />
      )}
      <div className="space-y-3">
        <h3 className="font-medium">{t("look")}</h3>
        <Tiles
          label={t("look")}
          className="grid-cols-2"
          value={style.look}
          options={(["box", "outline"] as const).map((look) => ({
            value: look,
            label: t(look === "box" ? "hookBox" : "hookOutline"),
            icon: (
              <span
                aria-hidden
                className="px-1.5 py-0.5 text-sm"
                style={{
                  fontFamily: `"${fontOf(style.font).family}"`,
                  ...(look === "box"
                    ? { background: colour, color: inkOn(colour) }
                    : {
                        color: colour,
                        WebkitTextStroke: "3px #000",
                        paintOrder: "stroke fill",
                      }),
                }}
              >
                {t("sampleOne")}
              </span>
            ),
          }))}
          onPick={(look) => set({ look })}
        />
      </div>
      <div className="space-y-3">
        <h3 className="font-medium">{t("font")}</h3>
        <FontPicker value={style.font} onChange={(font) => set({ font })} />
      </div>
      <Row icon={Palette} label={t("colour")} id="hook-colour">
        <Colour
          id="hook-colour"
          value={colour}
          onChange={(colour) => set({ colour })}
        />
      </Row>
      <Scale
        icon={ALargeSmall}
        label={t("size")}
        shown={t("percent", { n: Math.round(style.size * 100) })}
        min={0.5}
        max={1.3}
        step={0.05}
        value={style.size}
        onChange={(size) => set({ size: Math.round(size * 100) / 100 })}
      />
      <Scale
        icon={Timer}
        label={t("onScreen")}
        shown={t("seconds", { n: style.seconds.toFixed(1) })}
        min={1}
        max={6}
        step={0.1}
        value={style.seconds}
        onChange={(v) => set({ seconds: Math.round(v * 10) / 10 })}
      />
      <Scale
        icon={MoveVertical}
        label={t("height")}
        shown={t("percent", { n: Math.round((y / 1920) * 100) })}
        min={200}
        max={1750}
        step={10}
        value={y}
        onChange={(y) => set({ y })}
      />
      <Group title={t("movement")}>
        <Tiles
          label={t("movement")}
          className="grid-cols-4"
          value={style.enter}
          options={(Object.keys(ENTRANCES) as (keyof typeof ENTRANCES)[]).map(
            (enter) => {
              const Icon = ENTRANCES[enter]
              return {
                value: enter,
                label: t(`enter_${enter}`),
                icon: <Icon />,
              }
            }
          )}
          onPick={(enter) => set({ enter })}
        />
        {style.enter !== "none" && (
          <Scale
            icon={Gauge}
            label={t("pace")}
            shown={t("ms", { n: Math.round(220 * style.pace) })}
            min={0.4}
            max={3}
            step={0.1}
            value={style.pace}
            onChange={(pace) => set({ pace: Math.round(pace * 10) / 10 })}
          />
        )}
        <Row icon={Lightbulb} label={t("flash")} id="flash">
          <Switch
            id="flash"
            checked={style.flash}
            onCheckedChange={(flash) => set({ flash })}
          />
        </Row>
      </Group>
      {own && (
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={onDefault}>
            {t("styleDefault")}
          </Button>
          <Button variant="ghost" onClick={onReset}>
            {t("styleReset")}
          </Button>
        </div>
      )}
    </div>
  )
}
