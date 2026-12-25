import Box from '@mui/material/Box'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'

export interface ViewOption {
  id: string
  label: string
  count: number
}

interface Props {
  label: string
  /** How many rows there are before a part is chosen. */
  total: number
  options: ViewOption[]
  value: string
  onChange: (id: string) => void
  testId?: string
}

/** The parts of a list as words with their counts. "All" is chosen when nothing else is. */
export function ViewFilter({ label, total, options, value, onChange, testId = 'view' }: Props) {
  return (
    <ToggleButtonGroup
      exclusive
      size="small"
      value={value}
      onChange={(_, id: string | null) => onChange(id ?? '')}
      aria-label={label}
      sx={{ flexWrap: 'wrap', gap: 1, ml: -2 }}
    >
      {[{ id: '', label: 'All', count: total }, ...options].map((o) => (
        <ToggleButton key={o.id} value={o.id} data-testid={`${testId}-${o.id || 'all'}`}>
          {o.label}
          <Box component="span" sx={{ ml: 1.5, fontWeight: 400, color: 'text.secondary' }}>
            {o.count}
          </Box>
        </ToggleButton>
      ))}
    </ToggleButtonGroup>
  )
}
