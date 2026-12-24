import {
  ALargeSmall,
  CaseUpper,
  Gauge,
  Highlighter,
  Hourglass,
  MoveVertical,
  PenLine,
  Square,
  TimerReset,
  Type,
  WholeWord,
  Zap,
  type LucideIcon,
} from "lucide-react"
import type { CSSProperties, ReactNode } from "react"

import { FontPicker } from "@/components/font-picker"
import { Button } from "@/components/ui/button"
import { Colour } from "@/components/ui/colour"
import { Label } from "@/components/ui/label"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import { Tiles } from "@/components/ui/tiles"
import type { CaptionStyle, Look } from "@/lib/api"
import { t } from "@/lib/i18n"
import { inkOn } from "@/lib/stage"

const LOOKS: Look[] = [
  "pop",
  "slam",
  "line",
  "soft",
  "fill",
  "type",
  "neon",
  "box",
  "panel",
  "plain",
]

/** Looks whose movement has a length and a reach that can be set. */
const PACED: Look[] = [
  "pop",
  "slam",
  "line",
  "soft",
  "type",
  "neon",
  "box",
  "panel",
]
const REACHING: Look[] = ["pop", "slam", "line", "soft", "box", "panel"]
/** ms each movement takes at pace 1, as in stage.ts. "type" is the longest pause between two letters. */
const LASTS: Partial<Record<Look, number>> = {
  slam: 180,
  line: 80,
  soft: 180,
  panel: 180,
  type: 60,
}

/** Menus for how the spoken words look. The preview beside them is the real thing. */
export function CaptionStyleMenu({
  style,
  accent,
  y,
  own,
  onChange,
  onReset,
  onDefault,
}: {
  style: CaptionStyle
  accent: string
  /** where the captions are now, also when the layout decides */
  y: number
  own: boolean
  onChange: (style: CaptionStyle) => void
  onReset: () => void
  onDefault: () => void
}) {
  const set = (part: Partial<CaptionStyle>) => onChange({ ...style, ...part })
  const colour = style.colour ?? accent
  return (
    <div className="space-y-5">
      <div className="space-y-3">
        <h3 className="font-medium">{t("look")}</h3>
        <Tiles
          label={t("look")}
          value={style.look}
          options={LOOKS.map((look) => ({
            value: look,
            label: t(`look_${look}`),
            icon: <Sample look={look} colour={colour} text={style.text} />,
          }))}
          onPick={(look) => set({ look })}
        />
      </div>
      <div className="space-y-3">
        <h3 className="font-medium">{t("font")}</h3>
        <FontPicker value={style.font} onChange={(font) => set({ font })} />
      </div>
      <Row icon={Type} label={t("textColour")} id="text-colour">
        <Colour
          id="text-colour"
          value={style.text}
          onChange={(text) => set({ text })}
        />
      </Row>
      {style.look !== "plain" && style.look !== "type" && (
        <Row icon={Highlighter} label={t("wordColour")} id="word-colour">
          <Colour
            id="word-colour"
            value={colour}
            onChange={(colour) => set({ colour })}
          />
        </Row>
      )}
      {style.look !== "panel" && (
        <>
          <Scale
            icon={PenLine}
            label={t("outline")}
            shown={style.outline ? String(style.outline) : t("off")}
            min={0}
            max={14}
            step={1}
            value={style.outline}
            onChange={(outline) => set({ outline })}
          />
          {style.outline > 0 && (
            <Row icon={Square} label={t("outlineColour")} id="outline-colour">
              <Colour
                id="outline-colour"
                value={style.outline_colour}
                onChange={(outline_colour) => set({ outline_colour })}
              />
            </Row>
          )}
        </>
      )}
      <Row icon={CaseUpper} label={t("capitals")} id="capitals">
        <Switch
          id="capitals"
          checked={style.capitals}
          onCheckedChange={(capitals) => set({ capitals })}
        />
      </Row>
      <Scale
        icon={ALargeSmall}
        label={t("size")}
        shown={t("percent", { n: Math.round(style.size * 100) })}
        min={0.5}
        max={1.4}
        step={0.05}
        value={style.size}
        onChange={(size) => set({ size: Math.round(size * 100) / 100 })}
      />
      <Scale
        icon={WholeWord}
        label={t("wordsTogether")}
        shown={String(style.words)}
        min={1}
        max={6}
        step={1}
        value={style.words}
        onChange={(words) => set({ words })}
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
      {PACED.includes(style.look) && (
        <Group title={t("movement")}>
          <Scale
            icon={Gauge}
            label={t("pace")}
            shown={t("ms", {
              n: Math.round((LASTS[style.look] ?? 150) * style.pace),
            })}
            min={0.4}
            max={3}
            step={0.1}
            value={style.pace}
            onChange={(pace) => set({ pace: Math.round(pace * 10) / 10 })}
          />
          {REACHING.includes(style.look) && (
            <Scale
              icon={Zap}
              label={t("strength")}
              shown={t("percent", { n: Math.round(style.strength * 100) })}
              min={0}
              max={2}
              step={0.1}
              value={style.strength}
              onChange={(v) => set({ strength: Math.round(v * 10) / 10 })}
            />
          )}
        </Group>
      )}
      <Group title={t("timing")}>
        <Scale
          icon={Hourglass}
          label={t("hold")}
          shown={t("seconds", { n: style.hold.toFixed(1) })}
          min={0}
          max={2}
          step={0.1}
          value={style.hold}
          onChange={(v) => set({ hold: Math.round(v * 10) / 10 })}
        />
        <Scale
          icon={TimerReset}
          label={t("shift")}
          shown={
            style.shift
              ? t(style.shift > 0 ? "later" : "earlier", {
                  n: Math.abs(Math.round(style.shift * 1000)),
                })
              : t("withSound")
          }
          min={-0.5}
          max={0.5}
          step={0.05}
          value={style.shift}
          onChange={(v) => set({ shift: Math.round(v * 100) / 100 })}
        />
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

export function Group({
  title,
  children,
}: {
  title: string
  children: ReactNode
}) {
  return (
    <div className="space-y-5 border-t pt-5">
      <h3 className="font-medium">{title}</h3>
      {children}
    </div>
  )
}

export function Row({
  icon: Icon,
  label,
  id,
  children,
}: {
  icon: LucideIcon
  label: string
  id: string
  children: ReactNode
}) {
  return (
    <div className="flex min-h-8 items-center justify-between gap-4">
      <Label htmlFor={id}>
        <Icon className="size-4 text-muted-foreground" /> {label}
      </Label>
      {children}
    </div>
  )
}

export function Scale({
  icon: Icon,
  label,
  shown,
  onChange,
  value,
  ...range
}: {
  icon: LucideIcon
  label: string
  shown: string
  min: number
  max: number
  step: number
  value: number
  onChange: (value: number) => void
}) {
  return (
    <div className="space-y-2">
      <div className="flex justify-between">
        <span className="flex items-center gap-2 font-medium">
          <Icon className="size-4 text-muted-foreground" /> {label}
        </span>
        <span className="text-muted-foreground tabular-nums">{shown}</span>
      </div>
      <Slider
        aria-label={label}
        className="py-2"
        value={[value]}
        onValueChange={(v) => onChange((v as number[])[0])}
        {...range}
      />
    </div>
  )
}

/** Two words that move the way the look does, while the tile is chosen or pointed at (index.css). */
function Sample({
  look,
  colour,
  text,
}: {
  look: Look
  colour: string
  text: string
}) {
  return (
    <span
      aria-hidden
      className={`caption-sample caption-${look} flex h-8 items-center gap-1 px-1 text-sm`}
      style={
        {
          "--spot": colour,
          "--ink": inkOn(colour),
          "--text": text,
          fontFamily: "Montserrat Black",
        } as CSSProperties
      }
    >
      <span>{t("sampleOne")}</span>
      <span>{t("sampleTwo")}</span>
    </span>
  )
}
