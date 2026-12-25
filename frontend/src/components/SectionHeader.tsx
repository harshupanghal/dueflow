import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { readOnlyByScreenReader } from '../theme/tokens'

interface Props {
  id: string
  title: ReactNode
  /** The tab above already says it: the title is then kept for screen readers only. */
  underTab?: boolean
  hint?: ReactNode
  /** What a person usually comes to this section to do. */
  action?: ReactNode
}

/** The heading of a section, a line on what it holds, and its action on the right. */
export function SectionHeader({ id, title, underTab = false, hint, action }: Props) {
  return (
    <Box
      sx={{
        position: 'relative',
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: underTab ? 'center' : 'flex-start',
        gap: 3,
        mb: 4,
      }}
    >
      <Box sx={{ flex: '1 1 260px', minWidth: 0 }}>
        <Typography
          id={id}
          variant="h6"
          component="h2"
          sx={underTab ? readOnlyByScreenReader : undefined}
        >
          {title}
        </Typography>
        {hint && (
          <Typography
            component="div"
            variant="body2"
            color="textSecondary"
            sx={{ mt: underTab ? 0 : 1, maxWidth: '68ch' }}
          >
            {hint}
          </Typography>
        )}
      </Box>
      {action}
    </Box>
  )
}
