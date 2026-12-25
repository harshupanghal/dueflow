import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { money } from '../../components/money'
import type { Receivables } from '../../api/types'

const AGE_LABELS: Record<string, string> = {
  '0-30': '0–30 days',
  '31-60': '31–60 days',
  '61-90': '61–90 days',
  '90+': 'Over 90 days',
}

/** The workspace's totals and how long the outstanding money has been owed. Every figure is the
 *  backend's; nothing is added up here. */
export function ReceivablesSummary({ summary }: { summary: Receivables['summary'] }) {
  const others = [
    ['Invoiced', summary.invoiced, 'receivables-invoiced'],
    ['Received', summary.received, 'receivables-received'],
    ['Deductions', summary.adjusted, 'receivables-adjusted'],
    ['Overpaid', summary.overpaid, 'receivables-overpaid'],
  ] as const
  return (
    <>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', columnGap: 16, rowGap: 6 }}>
        <Box data-testid="receivables-outstanding">
          <Typography variant="body2" color="textSecondary">
            Outstanding
          </Typography>
          <Typography variant="h4" component="p">
            {money(summary.outstanding)}
          </Typography>
        </Box>
        <Box
          component="dl"
          aria-label="Outstanding by days since invoice date"
          data-testid="receivables-ageing"
          sx={{
            flexGrow: 1,
            maxWidth: 620,
            display: 'grid',
            gap: 4,
            m: 0,
            gridTemplateColumns: {
              xs: 'repeat(2, minmax(0, 1fr))',
              sm: 'repeat(4, minmax(0, 1fr))',
            },
          }}
        >
          {Object.entries(AGE_LABELS).map(([bucket, label]) => (
            <Box key={bucket}>
              <Typography component="dt" variant="body2" color="textSecondary">
                {label}
              </Typography>
              <Typography component="dd" sx={{ m: 0, mt: 1, fontWeight: 500 }}>
                {money(summary.outstandingByAge[bucket] ?? '0.00')}
              </Typography>
            </Box>
          ))}
        </Box>
      </Box>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', columnGap: 6, rowGap: 1, mt: 5 }}>
        {others.map(([label, value, testId]) => (
          <Typography key={testId} variant="body2" color="textSecondary" data-testid={testId}>
            {label} {money(value)}
          </Typography>
        ))}
      </Box>
      {summary.unagedOutstanding !== '0.00' && (
        <Typography variant="body2" color="textSecondary" sx={{ mt: 2 }}>
          {money(summary.unagedOutstanding)} is owed on cases with no confirmed invoice date, so it
          is not aged.
        </Typography>
      )}
    </>
  )
}
