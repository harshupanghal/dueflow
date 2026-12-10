import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { ink } from '../../theme/tokens'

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
      aria-labelledby="safeguards-heading"
      sx={{ bgcolor: ink.background, color: ink.text, px: 4, py: { xs: 12, md: 20 } }}
    >
      <Box sx={{ maxWidth: 1080, mx: 'auto' }}>
        <Typography id="safeguards-heading" variant="h4" component="h2">
          Careful with money and with your name
        </Typography>
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' },
            columnGap: 12,
            rowGap: 8,
            mt: 10,
          }}
        >
          {SAFEGUARDS.map(([title, text]) => (
            <Box key={title}>
              <Typography variant="h6" component="h3">
                {title}
              </Typography>
              <Typography sx={{ color: ink.muted, mt: 1, maxWidth: '44ch' }}>{text}</Typography>
            </Box>
          ))}
        </Box>
        <Button
          component={Link}
          to="/signup"
          size="large"
          variant="contained"
          sx={{
            mt: 12,
            bgcolor: ink.text,
            color: ink.background,
            '&:hover': { bgcolor: ink.muted },
          }}
        >
          Create your workspace
        </Button>
      </Box>
    </Box>
  )
}
