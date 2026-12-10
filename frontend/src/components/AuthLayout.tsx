import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { ink } from '../theme/tokens'
import { Brand } from './Brand'
import { Icon } from './Icon'

const PROMISES = [
  'Amounts and quantities count only after a person confirms them.',
  'Every claim in a message quotes the document it came from.',
  'Nothing reaches a buyer without the Owner’s approval.',
]

/** The frame for signing in, signing up and joining. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <Box sx={{ display: 'flex', flexDirection: { xs: 'column', md: 'row' }, minHeight: '100vh' }}>
      <Box
        component="aside"
        sx={{
          bgcolor: ink.background,
          color: ink.text,
          width: { md: '44%' },
          p: { xs: 4, md: 14 },
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          gap: 8,
        }}
      >
        <Brand />
        <Box sx={{ display: { xs: 'none', md: 'block' }, maxWidth: 440 }}>
          <Typography variant="h4" component="p">
            Know the paperwork agrees before you chase the payment.
          </Typography>
          <Box component="ul" sx={{ listStyle: 'none', p: 0, mt: 8 }}>
            {PROMISES.map((text) => (
              <Box component="li" key={text} sx={{ display: 'flex', gap: 3, mb: 4 }}>
                <Icon name="check" />
                <Typography sx={{ color: ink.muted }}>{text}</Typography>
              </Box>
            ))}
          </Box>
        </Box>
        <span />
      </Box>
      <Box sx={{ flexGrow: 1, display: 'grid', placeItems: 'center', p: 4 }}>
        <Box sx={{ width: '100%', maxWidth: 380 }}>{children}</Box>
      </Box>
    </Box>
  )
}
