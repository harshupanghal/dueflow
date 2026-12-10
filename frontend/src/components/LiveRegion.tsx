import Box from '@mui/material/Box'

interface Props {
  message: string
  politeness?: 'polite' | 'assertive'
}

// Present but visually hidden, so screen readers announce each new message.
const visuallyHidden = {
  position: 'absolute',
  width: 1,
  height: 1,
  m: '-1px',
  p: 0,
  overflow: 'hidden',
  clip: 'rect(0 0 0 0)',
  whiteSpace: 'nowrap',
  border: 0,
} as const

/** Announces changes to assistive technology; always rendered, even with an empty message. */
export function LiveRegion({ message, politeness = 'polite' }: Props) {
  return (
    <Box
      role={politeness === 'assertive' ? 'alert' : 'status'}
      aria-live={politeness}
      aria-atomic="true"
      sx={visuallyHidden}
    >
      {message}
    </Box>
  )
}
