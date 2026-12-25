import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { ink } from '../../theme/tokens'
import { PAGE } from './layout'
import { PaperCheck } from './PaperCheck'
import { StartButton } from './StartButton'

export function Hero() {
  return (
    <Box component="section" sx={{ color: ink.text, bgcolor: ink.background, mt: '-1px' }}>
      <Box
        sx={{
          ...PAGE,
          pt: { xs: 12, md: 20 },
          pb: { xs: 16, md: 24 },
          display: 'grid',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 1fr) minmax(0, 580px)' },
          columnGap: 18,
          rowGap: 14,
          alignItems: 'center',
        }}
      >
        <div>
          <Typography
            variant="h4"
            component="h1"
            sx={{
              fontSize: { xs: '2.375rem', sm: '3rem', lg: '3.5rem' },
              lineHeight: 1.06,
              letterSpacing: '-0.03em',
            }}
          >
            Know what is holding up your orders and your money.
          </Typography>
          <Typography sx={{ color: ink.muted, fontSize: '1.125rem', mt: 6, maxWidth: '44ch' }}>
            DueFlow reads the papers your factory already has, finds the line where they disagree,
            and drafts the question that gets things moving.
          </Typography>
          <Box sx={{ mt: 9 }}>
            <StartButton />
          </Box>
          <Typography variant="body2" sx={{ color: ink.muted, mt: 4 }}>
            Start with one stuck invoice. Nothing is sent without approval.
          </Typography>
        </div>
        <PaperCheck />
      </Box>
    </Box>
  )
}
