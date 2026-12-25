import NativeSelect from '@mui/material/NativeSelect'
import OutlinedInput from '@mui/material/OutlinedInput'

interface Props {
  /** What it narrows by, read out; the chosen option says it on screen. */
  label: string
  testId: string
  value: string
  onChange: (value: string) => void
  /** The option that narrows nothing. */
  any?: string
  disabled?: boolean
  options: { value: string; label: string }[]
}

/** A filter beside the search: one value of many. */
export function QuietSelect({ label, testId, value, onChange, any, disabled, options }: Props) {
  const control = { 'aria-label': label, 'data-testid': testId }
  return (
    <NativeSelect
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value)}
      input={<OutlinedInput size="small" />}
      inputProps={control}
      sx={{ fontSize: '0.875rem', maxWidth: 240, flex: { xs: '1 1 140px', sm: '0 1 auto' } }}
    >
      {any && <option value="">{any}</option>}
      {options.map((o) => (
        <option key={o.value} value={o.value}>
          {o.label}
        </option>
      ))}
    </NativeSelect>
  )
}
