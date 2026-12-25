import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import { Link, Navigate } from 'react-router-dom'
import { useSession } from '../api/session'
import { Brand } from '../components/Brand'
import { Hero } from '../features/landing/Hero'
import { InvoiceStory } from '../features/landing/InvoiceStory'
import { PAGE } from '../features/landing/layout'
import { Modules } from '../features/landing/Modules'
import { Safeguards } from '../features/landing/Safeguards'
import { ink } from '../theme/tokens'

const PARTS = [
  ['#invoices', 'Stuck invoices'],
  ['#everything', 'What it covers'],
  ['#safeguards', 'Safeguards'],
]

export default function LandingPage() {
  const { me } = useSession()
  if (me) return <Navigate to="/cases" replace />

  return (
    <Box sx={{ bgcolor: 'background.paper' }}>
      <Box component="header" sx={{ bgcolor: ink.background, color: ink.text }}>
        <Box sx={{ ...PAGE, display: 'flex', alignItems: 'center', gap: 2, py: 4 }}>
          <Brand />
          <Box
            component="nav"
            aria-label="On this page"
            sx={{ display: { xs: 'none', md: 'flex' }, gap: 2, ml: 10 }}
          >
            {PARTS.map(([to, name]) => (
              <Button key={to} href={to} sx={{ color: ink.muted }}>
                {name}
              </Button>
            ))}
          </Box>
          <Button component={Link} to="/login" sx={{ color: ink.text, ml: 'auto' }}>
            Sign in
          </Button>
        </Box>
      </Box>
      <Hero />
      <InvoiceStory />
      <Modules />
      <Safeguards />
    </Box>
  )
}
