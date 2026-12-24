export function Colour({
  id,
  label,
  value,
  onChange,
}: {
  id: string
  label?: string
  value: string
  onChange: (value: string) => void
}) {
  return (
    <input
      id={id}
      type="color"
      aria-label={label}
      className="h-9 w-14 cursor-pointer rounded-md border border-input bg-transparent p-1 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 pointer-coarse:h-10 [&::-webkit-color-swatch]:rounded-sm [&::-webkit-color-swatch]:border-0 [&::-webkit-color-swatch-wrapper]:p-0"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    />
  )
}
