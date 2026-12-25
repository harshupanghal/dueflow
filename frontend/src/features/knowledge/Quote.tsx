import Box from '@mui/material/Box'
import { chips } from '../../theme/tokens'
import type { QuotePart } from './types'

/** A source's own words, with the ones that were asked for marked. */
export function Quote({ parts }: { parts: QuotePart[] }) {
  return (
    <Box component="span" sx={{ whiteSpace: 'pre-line', overflowWrap: 'anywhere' }}>
      {parts.map((part, i) =>
        part.found ? (
          <Box
            component="mark"
            key={i}
            sx={{ bgcolor: chips.info.background, color: 'inherit', fontWeight: 600 }}
          >
            {part.text}
          </Box>
        ) : (
          part.text
        ),
      )}
    </Box>
  )
}
