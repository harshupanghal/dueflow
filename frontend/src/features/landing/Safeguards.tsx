import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { ink } from '../../theme/tokens'
import { ON_INK, PAGE } from './layout'

const SAFEGUARDS = [
  ['Nothing is sent on its own', 'Every message waits for the Owner’s approval.'],
  ['It says when it does not know', 'A value it cannot read reliably is left for you to enter.'],
  ['AI is your choice', 'It is off until the Owner turns it on. You can type values without it.'],
  [
    'Everything is on record',
    'Who confirmed, approved or sent each thing is kept in an audit log.',
  ],
]

export function Safeguards() {
  return (
    <Box
      component="section"
      id="safeguards"
      aria-labelledby="safeguards-heading"
      sx={{ bgcolor: ink.background, color: ink.text, py: { xs: 20, md: 28 } }}
    >
      <Box
        sx={{
          ...PAGE,
          display: 'grid',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 5fr) minmax(0, 7fr)' },
          columnGap: 24,
          rowGap: 12,
        }}
      >
        <div>
          <Typography
            id="safeguards-heading"
            variant="h4"
            component="h2"
            sx={{ fontSize: { xs: '1.75rem', md: '2.5rem' }, lineHeight: 1.12 }}
          >
            Careful with money and with your name
          </Typography>
          <Button
            component={Link}
            to="/signup"
            size="large"
            variant="contained"
            sx={{ mt: 10, ...ON_INK }}
          >
            Create your workspace
          </Button>
        </div>
        <Box component="dl" sx={{ m: 0 }}>
          {SAFEGUARDS.map(([title, text]) => (
            <Box
              key={title}
              sx={{
                display: 'grid',
                gridTemplateColumns: { xs: 'minmax(0, 1fr)', sm: '240px minmax(0, 1fr)' },
                columnGap: 6,
                rowGap: 1,
                py: 5,
                borderTop: `1px solid ${ink.hover}`,
              }}
            >
              <Box component="dt" sx={{ fontWeight: 600 }}>
                {title}
              </Box>
              <Box component="dd" sx={{ m: 0, color: ink.muted }}>
                {text}
              </Box>
            </Box>
          ))}
        </Box>
      </Box>
    </Box>
  )
}
