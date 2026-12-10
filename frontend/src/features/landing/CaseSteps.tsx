import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'

const STEPS = [
  [
    'Add the paperwork',
    'Purchase order, invoice, delivery challan, goods receipt and the buyer’s email. PDFs or photos.',
  ],
  [
    'Confirm the values',
    'Quantities and amounts are read for you, or typed. None counts until a person confirms it.',
  ],
  [
    'Run the checks',
    'Fixed rules compare quantities, prices, totals and dates. The same inputs always give the same answer.',
  ],
  [
    'Ask the buyer',
    'A message is drafted from what failed, quoting the page it came from. The Owner approves it.',
  ],
]

/** A real sequence, so it is numbered. */
export function CaseSteps() {
  return (
    <Box
      component="section"
      aria-labelledby="steps-heading"
      sx={{ maxWidth: 1080, mx: 'auto', px: 4, py: { xs: 12, md: 20 } }}
    >
      <Typography id="steps-heading" variant="h4" component="h2" sx={{ maxWidth: 640 }}>
        From a stuck invoice to a question your buyer can answer
      </Typography>
      <Box component="ol" sx={{ listStyle: 'none', p: 0, mt: 10, mb: 0 }}>
        {STEPS.map(([title, text], i) => (
          <Box
            component="li"
            key={title}
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: '48px 1fr', md: '72px 280px 1fr' },
              columnGap: 4,
              rowGap: 1,
              py: 6,
              borderTop: 1,
              borderColor: 'divider',
              alignItems: 'baseline',
            }}
          >
            <Typography variant="h4" component="span" color="primary" aria-hidden="true">
              {i + 1}
            </Typography>
            <Typography variant="h6" component="h3">
              {title}
            </Typography>
            <Typography
              color="text.secondary"
              sx={{ gridColumn: { xs: 2, md: 3 }, maxWidth: '58ch' }}
            >
              {text}
            </Typography>
          </Box>
        ))}
      </Box>
    </Box>
  )
}
