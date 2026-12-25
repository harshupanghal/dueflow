import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import InputAdornment from '@mui/material/InputAdornment'
import TextField from '@mui/material/TextField'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { Icon } from './Icon'

/** The backend decides (`PASSWORD_MIN`); this only says beforehand what it will ask for. */
const LENGTH = 10

interface Props {
  label: string
  testId: string
  autoComplete: 'current-password' | 'new-password'
  value: string
  onChange: (value: string) => void
  /** Stands at the end of the label's line. */
  aside?: ReactNode
}

/** A password box whose text can be shown while typing. A new password says how long it must be. */
export function PasswordField({ label, testId, autoComplete, value, onChange, aside }: Props) {
  const [shown, setShown] = useState(false)
  const long = value.length >= LENGTH
  return (
    <Box sx={{ position: 'relative' }}>
      {aside && (
        <Box sx={{ position: 'absolute', right: 0, top: 8, fontSize: '0.875rem', zIndex: 1 }}>
          {aside}
        </Box>
      )}
      <TextField
        id={testId}
        label={label}
        type={shown ? 'text' : 'password'}
        autoComplete={autoComplete}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        size="small"
        margin="dense"
        fullWidth
        helperText={
          autoComplete === 'new-password' && (
            <Box
              component="span"
              sx={{
                display: 'flex',
                mt: 1.5,
                alignItems: 'center',
                gap: 1.5,
                color: long ? 'success.main' : undefined,
              }}
            >
              <Icon
                name={long ? 'success' : 'neutral'}
                weight={long ? 'fill' : 'bold'}
                sx={{ fontSize: 16 }}
              />
              {LENGTH} characters or more
            </Box>
          )
        }
        slotProps={{
          htmlInput: { 'data-testid': testId },
          input: {
            endAdornment: (
              <InputAdornment position="end">
                <Button size="small" aria-pressed={shown} onClick={() => setShown(!shown)}>
                  {shown ? 'Hide' : 'Show'}
                </Button>
              </InputAdornment>
            ),
          },
        }}
      />
    </Box>
  )
}
