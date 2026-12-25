import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import { Link } from 'react-router-dom'
import { Brand } from '../../components/Brand'
import { ink } from '../../theme/tokens'
import { PAGE } from './layout'

const PARTS = [
  ['#answers', 'What it answers'],
  ['#how', 'How it works'],
  ['#everything', 'What it covers'],
  ['#questions', 'Questions'],
]

export function LandingHeader() {
  return (
    <Box
      component="header"
      sx={{ bgcolor: ink.background, color: ink.text, position: 'sticky', top: 0, zIndex: 10 }}
    >
      <Box sx={{ ...PAGE, display: 'flex', alignItems: 'center', gap: 1, py: 3 }}>
        <Brand />
        <Box
          component="nav"
          aria-label="On this page"
          sx={{ display: { xs: 'none', md: 'flex' }, ml: 8 }}
        >
          {PARTS.map(([to, name]) => (
            <Button key={to} href={to} sx={{ color: ink.muted, '&:hover': { color: ink.text } }}>
              {name}
            </Button>
          ))}
        </Box>
        <Button component={Link} to="/login" sx={{ color: ink.text, ml: 'auto' }}>
          Sign in
        </Button>
        <Button
          component={Link}
          to="/signup"
          sx={{
            display: { xs: 'none', sm: 'inline-flex' },
            bgcolor: ink.hover,
            color: ink.text,
            '&:hover': { bgcolor: ink.line },
          }}
        >
          Create your workspace
        </Button>
      </Box>
    </Box>
  )
}
