import Button from '@mui/material/Button'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Icon } from './Icon'

/** The way from one record back to the list it belongs to. */
export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Button
      component={Link}
      to={to}
      size="small"
      startIcon={<Icon name="back" />}
      sx={{ ml: -3, mb: 2, color: 'text.secondary' }}
    >
      {children}
    </Button>
  )
}
