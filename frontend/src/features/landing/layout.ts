import { ink } from '../../theme/tokens'

/** The page's one column. */
export const PAGE = { maxWidth: 1200, mx: 'auto', px: { xs: 4, sm: 8 } } as const

/** The main button on the dark band. */
export const ON_INK = {
  bgcolor: ink.text,
  color: ink.background,
  '&:hover': { bgcolor: ink.muted },
} as const
