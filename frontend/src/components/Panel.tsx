import Box from '@mui/material/Box'
import type { ReactNode } from 'react'

/** One section of a page. Space and its heading set it apart; it draws no box. */
export function Panel({ children }: { children: ReactNode }) {
  return <Box sx={{ minWidth: 0, '& + &': { mt: 14 } }}>{children}</Box>
}
