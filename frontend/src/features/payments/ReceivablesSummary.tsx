import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { Receivables } from '../../api/types'

const AGE_LABELS: Record<string, string> = {
  '0-30': '0–30 days',
  '31-60': '31–60 days',
  '61-90': '61–90 days',
  '90+': 'Over 90 days',
}

function Figure({ label, value, testId }: { label: string; value: string; testId: string }) {
  return (
    <Box data-testid={testId}>
      <Typography variant="body2" color="text.secondary">
        {label}
      </Typography>
      <Typography variant="h6" component="p">
        {value}
      </Typography>
    </Box>
  )
}

/** The workspace's totals and how long the outstanding money has been owed. Every figure is the
 *  backend's; nothing is added up here. */
export function ReceivablesSummary({ summary }: { summary: Receivables['summary'] }) {
  return (
    <>
      <Box
        sx={{
          display: 'grid',
          gap: 4,
          gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', sm: 'repeat(5, minmax(0, 1fr))' },
        }}
      >
        <Figure label="Outstanding" value={summary.outstanding} testId="receivables-outstanding" />
        <Figure label="Received" value={summary.received} testId="receivables-received" />
        <Figure label="Deductions" value={summary.adjusted} testId="receivables-adjusted" />
        <Figure label="Invoiced" value={summary.invoiced} testId="receivables-invoiced" />
        <Figure label="Overpaid" value={summary.overpaid} testId="receivables-overpaid" />
      </Box>
      <Typography variant="subtitle2" component="h3" sx={{ mt: 5, mb: 2 }}>
        Outstanding by days since invoice date
      </Typography>
      <Box
        component="dl"
        data-testid="receivables-ageing"
        sx={{
          display: 'grid',
          gap: 2,
          m: 0,
          gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', sm: 'repeat(4, minmax(0, 1fr))' },
        }}
      >
        {Object.entries(AGE_LABELS).map(([bucket, label]) => (
          <Box key={bucket}>
            <Typography component="dt" variant="body2" color="text.secondary">
              {label}
            </Typography>
            <Typography component="dd" sx={{ m: 0, fontWeight: 600 }}>
              {summary.outstandingByAge[bucket] ?? '0.00'}
            </Typography>
          </Box>
        ))}
      </Box>
      {summary.unagedOutstanding !== '0.00' && (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
          {summary.unagedOutstanding} is owed on cases with no confirmed invoice date, so it is not
          aged.
        </Typography>
      )}
    </>
  )
}
