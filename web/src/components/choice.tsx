import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

/** A list to choose one from: value → what it is called. */
export function Choice<T extends string>({
  id,
  value,
  options,
  onChange,
}: {
  id: string
  value: T
  options: Record<T, string>
  onChange: (value: T) => void
}) {
  return (
    <Select
      items={options}
      value={value}
      onValueChange={(v) => v && onChange(v)}
    >
      <SelectTrigger id={id} className="w-44">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {Object.entries<string>(options).map(([v, label]) => (
          <SelectItem key={v} value={v}>
            {label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
