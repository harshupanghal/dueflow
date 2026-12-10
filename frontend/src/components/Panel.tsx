import Card from '@mui/material/Card'
import CardContent from '@mui/material/CardContent'
import type { ReactNode } from 'react'

/** The one surface that groups related content. Never nest one inside another. */
export function Panel({ children }: { children: ReactNode }) {
  return (
    <Card variant="outlined">
      <CardContent sx={{ p: { xs: 4, sm: 6 }, '&:last-child': { pb: { xs: 4, sm: 6 } } }}>
        {children}
      </CardContent>
    </Card>
  )
}
