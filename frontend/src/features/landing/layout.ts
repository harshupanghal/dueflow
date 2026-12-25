import { ink } from '../../theme/tokens'

/** The page's one column. */
export const PAGE = { maxWidth: 1200, mx: 'auto', px: { xs: 4, sm: 8 } } as const

export const EASE = 'cubic-bezier(0.16, 1, 0.3, 1)'

/** A section's heading. */
export const HEADING = {
  fontSize: { xs: '1.75rem', md: '2.5rem' },
  lineHeight: 1.12,
  letterSpacing: '-0.025em',
} as const

/** The main button on the dark band; its arrow leans forward under the pointer. */
export const ON_INK = {
  bgcolor: ink.text,
  color: ink.background,
  fontSize: '1rem',
  minHeight: 48,
  px: 5,
  '&:hover': { bgcolor: ink.muted },
  '& .MuiButton-endIcon': { transition: `transform 240ms ${EASE}` },
  '&:hover .MuiButton-endIcon': { transform: 'translateX(4px)' },
} as const
