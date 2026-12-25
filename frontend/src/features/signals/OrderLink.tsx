import Box from '@mui/material/Box'
import { Link } from 'react-router-dom'
import type { SignalOrder } from './types'

/** An order as a person knows it. The buyer is named, since two buyers may use one number. */
export function OrderLink({ order }: { order: SignalOrder }) {
  return (
    <>
      <Box component={Link} to={`/orders/${order.salesOrderId}`} sx={{ whiteSpace: 'nowrap' }}>
        {order.reference}
      </Box>
      , {order.buyerName}
    </>
  )
}
