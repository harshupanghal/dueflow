import InputAdornment from '@mui/material/InputAdornment'
import OutlinedInput from '@mui/material/OutlinedInput'
import { Icon } from './Icon'

interface Props {
  /** What can be searched, as the field shows it: "Order or buyer". */
  hint: string
  value: string
  onChange: (value: string) => void
  testId: string
}

export function SearchField({ hint, value, onChange, testId }: Props) {
  return (
    <OutlinedInput
      size="small"
      type="search"
      value={value}
      placeholder={hint}
      onChange={(e) => onChange(e.target.value)}
      startAdornment={
        <InputAdornment position="start">
          <Icon name="search" sx={{ fontSize: 18, color: 'text.secondary' }} />
        </InputAdornment>
      }
      inputProps={{ 'aria-label': `Search: ${hint}`, 'data-testid': testId, maxLength: 100 }}
      sx={{ width: { xs: '100%', sm: 280 }, fontSize: '0.875rem' }}
    />
  )
}
