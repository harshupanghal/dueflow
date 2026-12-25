import Box from '@mui/material/Box'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { OrderLink } from './OrderLink'
import type { SignalOrder, Signals } from './types'
import { hoursText } from './words'

/** What could not be checked, so that a quiet page is not read as a clean one. */
export function UnknownsPanel({ unknowns }: { unknowns: Signals['unknowns'] }) {
  const { noMaterialList, noWork, unmatchedWork } = unknowns
  if (noMaterialList.length + noWork.length + unmatchedWork.length === 0)
    return <Typography>Every open order was checked for material and working hours.</Typography>
  return (
    <section aria-label="Not checked" data-testid="signals-unknowns">
      <Stack spacing={6}>
        <Orders title="Orders without a material list" orders={noMaterialList} />
        <Orders title="Orders the work list does not name" orders={noWork} />
        {unmatchedWork.length > 0 && (
          <div>
            <Typography variant="subtitle1" component="h2" sx={{ mb: 1 }}>
              Rows of the work list that fit no single order
            </Typography>
            <Box component="ul" sx={{ m: 0, pl: 5 }}>
              {unmatchedWork.map((w) => (
                <Typography key={w.fileRow} component="li" variant="body2">
                  Row {w.fileRow}: {w.order}
                  {w.buyer && ` (${w.buyer})`}, {hoursText(w.hours)} at {w.centre}.{' '}
                  {w.problem === 'no-order'
                    ? 'No order has this number.'
                    : 'More than one buyer has this number, so add a buyer column.'}
                </Typography>
              ))}
            </Box>
          </div>
        )}
      </Stack>
    </section>
  )
}

function Orders({ title, orders }: { title: string; orders: SignalOrder[] }) {
  if (orders.length === 0) return null
  return (
    <div>
      <Typography variant="subtitle1" component="h2" sx={{ mb: 1 }}>
        {title}
      </Typography>
      <Box component="ul" sx={{ m: 0, pl: 5 }}>
        {orders.map((o) => (
          <Typography key={o.salesOrderId} component="li" variant="body2">
            <OrderLink order={o} />
          </Typography>
        ))}
      </Box>
    </div>
  )
}
