import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'

interface Props {
  title: ReactNode
  description?: ReactNode
  actions?: ReactNode
}

export function PageHeader({ title, description, actions }: Props) {
  return (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 3, alignItems: 'flex-start', mb: 8 }}>
      <Box sx={{ flexGrow: 1, minWidth: 0, flexBasis: 280 }}>
        <Typography variant="h5" component="h1">
          {title}
        </Typography>
        {description && (
          <Typography component="div" color="textSecondary" sx={{ mt: 1, maxWidth: '64ch' }}>
            {description}
          </Typography>
        )}
      </Box>
      {actions}
    </Box>
  )
}
