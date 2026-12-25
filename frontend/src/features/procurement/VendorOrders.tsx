import Typography from '@mui/material/Typography'
import { DeliveryChip } from '../../components/DeliveryChip'
import { Records } from '../../components/Records'
import { RowLink } from '../../components/RowLink'
import type { Column, View } from '../../components/useRows'
import { TIMING_LABELS, TIMINGS } from './timings'
import type { VendorDetail } from './types'

type Order = VendorDetail['orders'][number]

const VIEWS: View<Order>[] = TIMINGS.map((t) => ({
  id: t,
  label: TIMING_LABELS[t],
  match: (o) => o.timing === t,
}))

const COLUMNS: Column<Order>[] = [
  {
    id: 'order',
    header: 'Order',
    width: '28%',
    sortBy: (o) => o.reference,
    cell: (o) => (
      <RowLink to={`/procurement/${o.purchaseId}`} detail={o.purchaseTitle}>
        {o.reference}
      </RowLink>
    ),
  },
  { id: 'delivery', header: 'Delivery', cell: (o) => <DeliveryChip delivery={o} /> },
  { id: 'ordered', header: 'Ordered', sortBy: (o) => o.orderedOn, cell: (o) => o.orderedOn },
  {
    id: 'expected',
    header: 'Expected',
    sortBy: (o) => o.expectedOn,
    cell: (o) => o.expectedOn ?? 'Not stated',
  },
  { id: 'completed', header: 'Completed', cell: (o) => o.completedOn },
  {
    id: 'differences',
    header: 'Differences',
    right: true,
    sortBy: (o) => o.differences,
    cell: (o) => o.differences,
  },
]

export function VendorOrders({ orders }: { orders: Order[] }) {
  return (
    <section aria-labelledby="vendor-orders-title">
      <Typography id="vendor-orders-title" variant="h6" component="h2" sx={{ mb: 3 }}>
        Orders and deliveries
      </Typography>
      {orders.length === 0 ? (
        <Typography color="textSecondary">No orders placed with this supplier yet.</Typography>
      ) : (
        <Records
          label="Orders and deliveries"
          rows={orders}
          columns={COLUMNS}
          rowKey={(o) => o.orderId}
          rowTestId="vendor-order"
          search={{ hint: 'Order or purchase', text: (o) => `${o.reference} ${o.purchaseTitle}` }}
          views={VIEWS}
          pageSize={10}
        />
      )}
    </section>
  )
}
