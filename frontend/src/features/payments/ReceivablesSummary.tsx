import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { Receivables } from '../../api/types'
import { Figures } from '../../components/Figures'
import { money } from '../../components/money'
import { StackBar } from '../../components/StackBar'
import { series } from '../../theme/tokens'

const AGES = [
  ['0-30', '0–30 days'],
  ['31-60', '31–60 days'],
  ['61-90', '61–90 days'],
  ['90+', 'Over 90 days'],
] as const

/** The workspace's totals and how long the outstanding money has been owed. Every figure is the
 *  backend's; nothing is added up here. */
export function ReceivablesSummary({ summary }: { summary: Receivables['summary'] }) {
  const ages = AGES.map(([bucket, label], i) => ({
    label,
    value: summary.outstandingByAge[bucket] ?? '0.00',
    color: series.ages[i],
  }))
  return (
    <Box
      sx={{
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', lg: 'auto minmax(0, 1fr)' },
        columnGap: 20,
        rowGap: 7,
      }}
    >
      <div>
        <Box data-testid="receivables-outstanding">
          <Typography variant="body2" color="textSecondary">
            Outstanding
          </Typography>
          <Typography variant="h4" component="p">
            {money(summary.outstanding)}
          </Typography>
        </Box>
        <Box sx={{ mt: 4 }}>
          <Figures
            small
            figures={[
              { label: 'Invoiced', value: money(summary.invoiced), testId: 'receivables-invoiced' },
              { label: 'Received', value: money(summary.received), testId: 'receivables-received' },
              {
                label: 'Deductions',
                value: money(summary.adjusted),
                testId: 'receivables-adjusted',
              },
              { label: 'Overpaid', value: money(summary.overpaid), testId: 'receivables-overpaid' },
            ]}
          />
        </Box>
      </div>
      <div>
        <Typography variant="body2" color="textSecondary" sx={{ mb: 3 }}>
          Owed for how long since the invoice date
        </Typography>
        <StackBar parts={ages} height={12} />
        <Box
          component="dl"
          aria-label="Outstanding by days since invoice date"
          data-testid="receivables-ageing"
          sx={{
            display: 'grid',
            gap: 4,
            m: 0,
            mt: 4,
            gridTemplateColumns: {
              xs: 'repeat(2, minmax(0, 1fr))',
              sm: 'repeat(4, minmax(0, 1fr))',
            },
          }}
        >
          {ages.map(({ label, value, color }) => (
            <div key={label}>
              <Box
                component="dt"
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 1.5,
                  fontSize: '0.8125rem',
                  color: 'text.secondary',
                  '&::before': {
                    content: '""',
                    width: 10,
                    height: 10,
                    borderRadius: '3px',
                    bgcolor: color,
                  },
                }}
              >
                {label}
              </Box>
              <Typography component="dd" sx={{ m: 0, mt: 0.5, fontWeight: 600 }}>
                {money(value)}
              </Typography>
            </div>
          ))}
        </Box>
        {summary.unagedOutstanding !== '0.00' && (
          <Typography variant="body2" color="textSecondary" sx={{ mt: 3 }}>
            {money(summary.unagedOutstanding)} is owed on cases with no confirmed invoice date, so
            it is not aged.
          </Typography>
        )}
      </div>
    </Box>
  )
}
