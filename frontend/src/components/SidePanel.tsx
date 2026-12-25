import Box from '@mui/material/Box'
import Drawer from '@mui/material/Drawer'
import IconButton from '@mui/material/IconButton'
import Typography from '@mui/material/Typography'
import { useId } from 'react'
import type { ReactNode } from 'react'
import { Icon } from './Icon'

interface Props {
  open: boolean
  title: string
  /** One line on what this is, under its name. */
  hint?: ReactNode
  /** For reading a record with a table in it, rather than filling in a form. */
  roomy?: boolean
  onClose: () => void
  children: ReactNode
}

/** Where something new is added, or one record of a list is read: beside the list, which stays in
 *  view behind it. */
export function SidePanel({ open, title, hint, roomy = false, onClose, children }: Props) {
  const id = useId()
  return (
    <Drawer
      anchor="right"
      open={open}
      onClose={onClose}
      slotProps={{
        paper: {
          role: 'dialog',
          'aria-modal': true,
          'aria-labelledby': id,
          sx: { width: { xs: '100%', sm: roomy ? 640 : 460 }, p: { xs: 4, sm: 7 } },
        },
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 3, mb: 6 }}>
        <Box sx={{ flexGrow: 1, minWidth: 0 }}>
          <Typography id={id} variant="h6" component="h2">
            {title}
          </Typography>
          {hint && (
            <Typography variant="body2" component="div" color="textSecondary" sx={{ mt: 1 }}>
              {hint}
            </Typography>
          )}
        </Box>
        <IconButton aria-label="Close" onClick={onClose} sx={{ mr: -2, mt: -2 }}>
          <Icon name="close" />
        </IconButton>
      </Box>
      {children}
    </Drawer>
  )
}
