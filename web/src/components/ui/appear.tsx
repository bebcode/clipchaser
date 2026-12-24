import { useState, type ReactNode } from "react"

/** Opens and closes softly. Keeps what it showed last on screen until it has closed. */
export function Appear({
  show,
  as: Tag = "div",
  children,
}: {
  show: boolean
  as?: "div" | "li"
  children: ReactNode
}) {
  const [mounted, setMounted] = useState(show)
  const [still, setStill] = useState(show) // there from the start: nothing to announce
  const [last, setLast] = useState(children)
  if (show && !mounted) setMounted(true)
  if (show && last !== children) setLast(children)
  if (!mounted) return null
  return (
    <Tag
      data-slot="appear"
      data-closed={!show || undefined}
      data-still={still || undefined}
      inert={!show}
      onTransitionEnd={(e) => {
        if (
          show ||
          e.target !== e.currentTarget ||
          e.propertyName !== "grid-template-rows"
        )
          return
        setMounted(false)
        setStill(false)
      }}
    >
      <div>{show ? children : last}</div>
    </Tag>
  )
}
