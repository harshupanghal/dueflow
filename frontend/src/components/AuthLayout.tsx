import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ink } from '../theme/tokens'
import { Brand } from './Brand'
import { MatchDemo } from './MatchDemo'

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
        <Box
          component={Link}
          to="/"
          aria-label="DueFlow home"
          sx={{ color: 'inherit', textDecoration: 'none', alignSelf: 'flex-start' }}
        >
          <Brand />
        </Box>
        <Box sx={{ display: { xs: 'none', md: 'block' }, maxWidth: 480 }}>
          <Typography variant="h4" component="p" sx={{ mb: 8 }}>
            Know the paperwork agrees before you chase the payment.
          </Typography>
          <MatchDemo />
        </Box>
        <span />
      </Box>
      <Box sx={{ flexGrow: 1, display: 'grid', placeItems: 'center', p: 4 }}>
        <Box sx={{ width: '100%', maxWidth: 380 }}>{children}</Box>
      </Box>
    </Box>
  )
}
