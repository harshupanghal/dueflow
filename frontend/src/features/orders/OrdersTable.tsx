import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { OrderStateChip } from './OrderStateChip'
import type { OrderList, OrderSummary } from './types'
import { reasonText } from '../../components/orderReasons'

const NOWRAP = { whiteSpace: 'nowrap' } as const

/** Every customer order in the order the backend gives: what needs attention first. */
export function OrdersTable() {
  const { state, data, error, reload } = useResource(() => api.get<OrderList>('/v1/orders'), [])
  return (
    <DataRegion
      state={state}
      error={error}
      onRetry={reload}
      emptyPrompt={
        <EmptyState
          icon="orders"
          title="No customer orders yet."
          hint="Add an order from a CSV export to see what is late, short or waiting, and why."
          testId="orders-empty"
        />
      }
    >
      <TableContainer>
        <Table size="small" aria-label="Customer orders">
          <TableHead>
            <TableRow>
              <TableCell>Order</TableCell>
              <TableCell>Buyer</TableCell>
              <TableCell sx={NOWRAP}>Promised by</TableCell>
              <TableCell>Status</TableCell>
              <TableCell sx={{ minWidth: 200 }}>Why</TableCell>
              <TableCell>Responsible</TableCell>
              <TableCell align="right" sx={NOWRAP}>
                Items sent
              </TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data?.items.map((o) => (
              <TableRow key={o.salesOrderId} hover data-testid="order-row">
                <TableCell sx={NOWRAP}>
                  <Link to={`/orders/${o.salesOrderId}`}>{o.reference}</Link>
                </TableCell>
                <TableCell sx={NOWRAP}>{o.buyerName}</TableCell>
                <TableCell sx={NOWRAP}>{o.dueOn ?? 'Not recorded'}</TableCell>
                <TableCell>
                  <OrderStateChip state={o.state} />
                </TableCell>
                <TableCell>
                  <Why order={o} />
                </TableCell>
                <TableCell sx={{ overflowWrap: 'anywhere', minWidth: 120 }}>
                  {o.assignee?.email ?? 'Nobody yet'}
                </TableCell>
                <TableCell align="right">
                  {o.itemsDispatched} of {o.itemCount}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </DataRegion>
  )
}

function Why({ order }: { order: OrderSummary }) {
  const [first, ...rest] = order.reasons
  if (order.deliveredOn) return <>Completed on {order.deliveredOn}</>
  if (!first) return <>—</>
  return (
    <>
      {reasonText(first)}
      {rest.length > 0 && (
        <Typography variant="body2" color="textSecondary">
          and {rest.length} more
        </Typography>
      )}
    </>
  )
}
