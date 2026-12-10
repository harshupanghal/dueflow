import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { Link, Navigate } from 'react-router-dom'
import { useSession } from '../api/session'
import { Brand } from '../components/Brand'
import { MatchDemo } from '../components/MatchDemo'
import { CaseSteps } from '../features/landing/CaseSteps'
import { Safeguards } from '../features/landing/Safeguards'

export default function LandingPage() {
  const { me } = useSession()
  if (me) return <Navigate to="/cases" replace />

  return (
    <Box sx={{ bgcolor: 'background.paper' }}>
      <Box
        component="header"
        sx={{
          maxWidth: 1080,
          mx: 'auto',
          display: 'flex',
          alignItems: 'center',
          gap: 2,
          px: 4,
          py: 4,
        }}
      >
        <Box sx={{ flexGrow: 1 }}>
          <Brand onLight />
        </Box>
        <Button component={Link} to="/login">
          Sign in
        </Button>
        <Button component={Link} to="/signup" variant="outlined">
          Sign up
        </Button>
      </Box>
      <Box
        component="section"
        sx={{
          maxWidth: 1080,
          mx: 'auto',
          px: 4,
          py: { xs: 8, md: 16 },
          display: 'grid',
          gap: 12,
          alignItems: 'center',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 1fr) minmax(0, 480px)' },
        }}
      >
        <Box>
          <Typography
            variant="h4"
            component="h1"
            sx={{ fontSize: { xs: '2.25rem', md: '3.25rem' }, lineHeight: 1.1 }}
          >
            Find out why an invoice is stuck.
          </Typography>
          <Typography color="text.secondary" sx={{ fontSize: '1.125rem', mt: 6, maxWidth: '46ch' }}>
            DueFlow compares your purchase order, delivery proof and invoice, shows where they
            disagree, and drafts the question to your buyer.
          </Typography>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 3, mt: 10 }}>
            <Button component={Link} to="/signup" variant="contained" size="large">
              Create your workspace
            </Button>
            <Button component={Link} to="/login" size="large">
              I already have one
            </Button>
          </Box>
        </Box>
        <Box
          sx={{
            bgcolor: 'background.default',
            borderRadius: 4,
            p: { xs: 3, sm: 6 },
            display: 'grid',
            placeItems: 'center',
          }}
        >
          <MatchDemo />
        </Box>
      </Box>
      <CaseSteps />
      <Safeguards />
    </Box>
  )
}
