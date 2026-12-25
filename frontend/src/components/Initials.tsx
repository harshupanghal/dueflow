import Box from '@mui/material/Box'
import { chips } from '../theme/tokens'

/** A round mark with the first two letters of a name or address; decoration beside the full text. */
export function Initials({ of }: { of: string }) {
  return (
    <Box
      aria-hidden="true"
      sx={{
        display: 'grid',
        placeItems: 'center',
        width: 32,
        height: 32,
        flexShrink: 0,
        borderRadius: '50%',
        bgcolor: chips.info.background,
        color: chips.info.text,
        fontSize: '0.75rem',
        fontWeight: 600,
        textTransform: 'uppercase',
      }}
    >
      {of.replace(/[^a-z0-9]/gi, '').slice(0, 2)}
    </Box>
  )
}
