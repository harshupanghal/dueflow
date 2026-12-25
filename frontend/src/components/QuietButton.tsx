import Button from '@mui/material/Button'
import type { ButtonProps } from '@mui/material/Button'

/** An action a row offers but seldom needs (remove, undo, unlink): there, without shouting. */
export function QuietButton(props: ButtonProps) {
  return (
    <Button
      size="small"
      {...props}
      sx={{ color: 'text.secondary', minWidth: 0, px: 2, '&:hover': { color: 'text.primary' } }}
    />
  )
}
