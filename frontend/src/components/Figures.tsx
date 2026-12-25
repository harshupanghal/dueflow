import Box from '@mui/material/Box'
import type { ReactNode } from 'react'

export interface Figure {
  label: string
  value: ReactNode
  /** It needs somebody's attention. */
  bad?: boolean
  testId?: string
}

/** A few figures read together, each under its name. */
export function Figures({ figures, small = false }: { figures: Figure[]; small?: boolean }) {
  return (
    <Box
      component="dl"
      sx={{ display: 'flex', flexWrap: 'wrap', columnGap: small ? 7 : 10, rowGap: 3, m: 0 }}
    >
      {figures.map(({ label, value, bad, testId }) => (
        <Box key={label} data-testid={testId}>
          <Box component="dt" sx={{ fontSize: '0.8125rem', color: 'text.secondary' }}>
            {label}
          </Box>
          <Box
            component="dd"
            sx={{
              m: 0,
              fontSize: small ? '0.9375rem' : '1.125rem',
              fontWeight: small ? 500 : 600,
              color: bad ? 'error.main' : undefined,
            }}
          >
            {value}
          </Box>
        </Box>
      ))}
    </Box>
  )
}
