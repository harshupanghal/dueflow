import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { MatchDemo } from '../../components/MatchDemo'
import { CaseSteps } from './CaseSteps'
import { PAGE } from './layout'

/** The work DueFlow began with: one invoice the buyer will not pay. */
export function InvoiceStory() {
  return (
    <Box
      component="section"
      id="invoices"
      aria-labelledby="invoices-heading"
      sx={{ ...PAGE, py: { xs: 20, md: 32 } }}
    >
      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 1fr) minmax(0, 520px)' },
          columnGap: 24,
          rowGap: 12,
          alignItems: 'start',
        }}
      >
        <div>
          <Typography
            id="invoices-heading"
            variant="h4"
            component="h2"
            sx={{ fontSize: { xs: '1.75rem', md: '2.5rem' }, lineHeight: 1.12 }}
          >
            An invoice is stuck because two papers disagree. See which.
          </Typography>
          <CaseSteps />
        </div>
        <Box
          sx={{
            bgcolor: 'background.default',
            borderRadius: 3,
            p: { xs: 4, sm: 8 },
            position: { md: 'sticky' },
            top: 32,
          }}
        >
          <MatchDemo />
        </Box>
      </Box>
    </Box>
  )
}
