/** A press that cannot do anything yet still answers: what is missing shakes. */
export function shake(element: Element | null | undefined) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return
  element?.animate(
    { translate: ["0", "-8px", "8px", "-5px", "5px", "-2px", "0"] },
    { duration: 360, easing: "ease-out" }
  )
}

/** The same for an empty field: it also turns red, until something is typed. */
export function nudge(field: HTMLInputElement | null) {
  if (!field) return
  shake(field)
  field.focus()
  field.setAttribute("aria-invalid", "true")
  field.addEventListener("input", () => field.removeAttribute("aria-invalid"), {
    once: true,
  })
}
