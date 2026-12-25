import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { useTitle } from './useTitle'

interface Props {
  title: ReactNode
  /** How the record stands, beside its name. */
  status?: ReactNode
  description?: ReactNode
  actions?: ReactNode
}

export function PageHeader({ title, status, description, actions }: Props) {
  useTitle(typeof title === 'string' ? title : null)
  return (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 3, alignItems: 'flex-start', mb: 8 }}>
      <Box sx={{ flexGrow: 1, minWidth: 0, flexBasis: 280 }}>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', columnGap: 3 }}>
          <Typography variant="h5" component="h1" sx={{ overflowWrap: 'anywhere' }}>
            {title}
          </Typography>
          {status}
        </Box>
        {description && (
          <Typography component="div" color="textSecondary" sx={{ mt: 1, maxWidth: '64ch' }}>
            {description}
          </Typography>
        )}
      </Box>
      {actions && (
        // On a phone a text button starts on the same line as the title above it.
        <Box sx={{ '& > .MuiButton-text:first-of-type': { ml: { xs: -3.5, sm: 0 } } }}>
          {actions}
        </Box>
      )}
    </Box>
  )
}
