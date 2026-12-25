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
    <Box component="ol" sx={{ listStyle: 'none', p: 0, mt: 10, mb: 0 }}>
      {STEPS.map(([title, text], i) => (
        <Box component="li" key={title} sx={{ display: 'flex', gap: 5, pb: 8 }}>
          <Typography
            component="span"
            color="primary"
            aria-hidden="true"
            sx={{ fontSize: '1.25rem', fontWeight: 600, lineHeight: 1.4, width: 16 }}
          >
            {i + 1}
          </Typography>
          <div>
            <Typography variant="h6" component="h3">
              {title}
            </Typography>
            <Typography color="textSecondary" sx={{ maxWidth: '52ch', mt: 1 }}>
              {text}
            </Typography>
          </div>
        </Box>
      ))}
    </Box>
  )
}
