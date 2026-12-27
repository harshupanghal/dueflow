import Box from '@mui/material/Box'
import Tooltip from '@mui/material/Tooltip'
import { money } from '../../components/money'
import { series } from '../../theme/tokens'
import type { Month } from './types'
import { monthName } from './words'

const HEIGHT = 180
const SERIES = [
  { key: 'invoiced', label: 'Invoiced', color: series.held },
  { key: 'received', label: 'Received', color: series.received },
] as const

/** Money invoiced and received, month beside month. The bars are drawn from the backend's figures;
 *  the figures themselves are in the table under it, and on each month when it is pointed at. */
export function MonthChart({ months }: { months: Month[] }) {
  const amounts = months.flatMap((m) => [m.invoiced, m.received])
  const top = amounts.reduce((a, b) => (Number(b) > Number(a) ? b : a), '0.00')
  const height = (amount: string) => (Number(amount) / Number(top)) * HEIGHT
  return (
    <Box component="figure" sx={{ m: 0, mb: 8 }}>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 5, fontSize: '0.8125rem', mb: 4 }}>
        {SERIES.map((s) => (
          <Box key={s.key} sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            <Box sx={{ width: 10, height: 10, borderRadius: '3px', bgcolor: s.color }} />
            {s.label}
          </Box>
        ))}
      </Box>
      <Box sx={{ borderTop: 1, borderColor: 'divider', position: 'relative' }}>
        <Box
          component="span"
          sx={{
            position: 'absolute',
            top: 2,
            fontSize: '0.75rem',
            color: 'text.secondary',
            bgcolor: 'background.paper',
            pr: 1,
          }}
        >
          {money(top)}
        </Box>
        <Box
          component="ul"
          aria-label="Invoiced and received by month"
          sx={{ display: 'flex', m: 0, p: 0, listStyle: 'none', pt: 6 }}
        >
          {months.map((m) => (
            <Tooltip
              key={m.month}
              title={
                <>
                  {monthName(m.month, 'long')}
                  <br />
                  Invoiced {money(m.invoiced)}
                  <br />
                  Received {money(m.received)}
                </>
              }
            >
              <Box
                component="li"
                tabIndex={0}
                sx={{
                  flex: '1 1 0',
                  minWidth: 0,
                  textAlign: 'center',
                  borderRadius: 1,
                  '&:hover, &:focus-visible': { bgcolor: 'action.hover' },
                }}
              >
                <Box
                  sx={{
                    height: HEIGHT,
                    display: 'flex',
                    alignItems: 'flex-end',
                    justifyContent: 'center',
                    gap: '2px',
                    borderBottom: 1,
                    borderColor: 'divider',
                  }}
                >
                  {SERIES.map((s) => (
                    <Box
                      key={s.key}
                      sx={{
                        width: '30%',
                        maxWidth: 18,
                        height: height(m[s.key]),
                        bgcolor: s.color,
                        borderRadius: '4px 4px 0 0',
                      }}
                    />
                  ))}
                </Box>
                <Box component="span" sx={{ fontSize: '0.75rem', color: 'text.secondary' }}>
                  {monthName(m.month, 'short')}
                </Box>
              </Box>
            </Tooltip>
          ))}
        </Box>
      </Box>
    </Box>
  )
}
