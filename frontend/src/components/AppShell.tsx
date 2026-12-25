import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { useSession } from '../api/session'
import { ink } from '../theme/tokens'
import { Brand } from './Brand'
import { Icon } from './Icon'
import type { IconName } from './Icon'

const ICONS: Record<string, IconName> = {
  Overview: 'overview',
  Cases: 'cases',
  Orders: 'orders',
  Stock: 'stock',
  Approvals: 'approvals',
  Payments: 'payments',
  Procurement: 'procurement',
  Records: 'records',
  Knowledge: 'knowledge',
  Team: 'team',
  Audit: 'audit',
}

const link = {
  justifyContent: 'flex-start',
  flexShrink: 0, // on a narrow screen the row scrolls instead of overlapping
  color: ink.muted,
  '&:hover': { bgcolor: ink.hover, color: ink.text },
  '&.active': { bgcolor: ink.hover, color: ink.text },
} as const

/** Navigation beside the page on a wide screen, above it on a narrow one. */
export function AppShell({
  pages,
  children,
}: {
  pages: { path: string; label: string }[]
  children: ReactNode
}) {
  const { me, signOut } = useSession()
  if (!me) return <Box component="main">{children}</Box>
  return (
    <Box sx={{ display: 'flex', flexDirection: { xs: 'column', md: 'row' }, minHeight: '100vh' }}>
      <Box
        component="header"
        sx={{
          bgcolor: ink.background,
          color: ink.text,
          width: { md: 216 },
          flexShrink: 0,
          position: { md: 'sticky' },
          top: 0,
          height: { md: '100vh' },
          display: 'flex',
          flexDirection: { xs: 'row', md: 'column' },
          flexWrap: { xs: 'wrap', md: 'nowrap' },
          alignItems: { xs: 'center', md: 'stretch' },
          gap: { xs: 1, md: 4 },
          p: { xs: 2, md: 3 },
        }}
      >
        <Brand />
        <Box
          component="nav"
          aria-label="Main"
          sx={{
            display: 'flex',
            flexDirection: { xs: 'row', md: 'column' },
            order: { xs: 3, md: 0 },
            width: '100%',
            overflowX: 'auto',
            gap: 1,
          }}
        >
          {pages.map((r) => (
            <Button
              key={r.path}
              component={NavLink}
              to={r.path}
              startIcon={ICONS[r.label] && <Icon name={ICONS[r.label]} />}
              data-testid={`nav-${r.label.toLowerCase()}`}
              sx={link}
            >
              {r.label}
            </Button>
          ))}
        </Box>
        <Box sx={{ mt: { md: 'auto' }, ml: { xs: 'auto', md: 0 }, minWidth: 0 }}>
          <Box sx={{ display: { xs: 'none', md: 'block' }, mb: 2 }}>
            <Typography variant="body2" noWrap title={me.email}>
              {me.email}
            </Typography>
            <Typography variant="caption" sx={{ color: ink.muted, textTransform: 'capitalize' }}>
              {me.role.replace(/-/g, ' ')}
            </Typography>
          </Box>
          <Button data-testid="sign-out" onClick={() => void signOut()} sx={link}>
            Sign out
          </Button>
        </Box>
      </Box>
      <Box component="main" sx={{ flexGrow: 1, minWidth: 0, p: { xs: 4, md: 6, xl: 8 } }}>
        <Box sx={{ maxWidth: 1520, mx: 'auto' }}>{children}</Box>
      </Box>
    </Box>
  )
}
