import Box from '@mui/material/Box'
import { useId } from 'react'
import type { ReactNode } from 'react'
import { SectionHeader } from '../../components/SectionHeader'

interface Props {
  title: string
  hint?: ReactNode
  children: ReactNode
}

/** One setting: what it is on the left, the way to change it on the right. */
export function SettingsSection({ title, hint, children }: Props) {
  const id = useId()
  return (
    <Box
      component="section"
      aria-labelledby={id}
      sx={{
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '300px minmax(0, 1fr)' },
        columnGap: 12,
        py: 8,
        '&:first-of-type': { pt: 0 },
        '& + &': { borderTop: 1, borderColor: 'divider' },
      }}
    >
      <SectionHeader id={id} title={title} hint={hint} />
      <Box sx={{ minWidth: 0 }}>{children}</Box>
    </Box>
  )
}
