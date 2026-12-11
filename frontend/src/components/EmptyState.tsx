import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { Icon } from './Icon'
import type { IconName } from './Icon'

interface Props {
  icon: IconName
  title: ReactNode
  hint?: ReactNode
  testId?: string
}

/** What a region shows before it has anything: what belongs here and how it gets there. */
export function EmptyState({ icon, title, hint, testId }: Props) {
  return (
    <Box
      sx={{
        textAlign: 'center',
        py: 12,
        px: 6,
        borderRadius: 3,
        bgcolor: 'background.default',
      }}
    >
      <Box
        sx={{
          display: 'inline-grid',
          placeItems: 'center',
          width: 56,
          height: 56,
          mb: 3,
          borderRadius: '50%',
          bgcolor: 'background.paper',
          color: 'primary.main',
        }}
      >
        <Icon name={icon} sx={{ fontSize: 28 }} />
      </Box>
      <Typography variant="subtitle1" data-testid={testId}>
        {title}
      </Typography>
      {hint && (
        <Typography variant="body2" color="text.secondary" sx={{ mx: 'auto', maxWidth: '46ch' }}>
          {hint}
        </Typography>
      )}
    </Box>
  )
}
