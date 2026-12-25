import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { DataTable } from '../../components/DataTable'
import { Figures } from '../../components/Figures'
import { RowLink } from '../../components/RowLink'
import { StatusChip } from '../../components/StatusChip'
import type { ChipKind } from '../../theme/tokens'
import type { NeededItem } from './types'
import { withUnit } from './words'

type ItemOrder = NeededItem['orders'][number]

/** One item: where its quantity stands, the orders it is for, and supply nobody linked yet. */
export function ItemDetail({ item }: { item: NeededItem }) {
  const { unit } = item
  return (
    <Box sx={{ display: 'grid', gap: 7 }}>
      <div>
        <Figures
          figures={[
            { label: 'Needed', value: withUnit(item.needed, unit) },
            { label: 'In hand', value: item.inHand },
            { label: 'Coming', value: item.coming },
            { label: 'Short', value: item.short, bad: item.short !== '0' },
          ]}
        />
        <Typography variant="body2" color="textSecondary" sx={{ mt: 3 }}>
          {item.counted === null
            ? 'This item is not in the stock count.'
            : `${item.counted} counted${item.setAside && item.setAside !== '0' ? `, ${item.setAside} set aside` : ''}.`}
          {item.shared &&
            ' Each order counts the stock on its own list, which may be the same stock.'}
        </Typography>
      </div>
      <div>
        <Typography variant="subtitle1" component="h3" sx={{ mb: 1 }}>
          Orders, the earliest promise first
        </Typography>
        <DataTable
          label={`Orders that need ${item.item}`}
          rows={item.orders}
          rowKey={(o) => o.salesOrderId}
          rowTestId="item-order"
          columns={[
            {
              id: 'order',
              header: 'Order',
              cell: (o) => (
                <RowLink to={`/orders/${o.salesOrderId}`} detail={o.buyerName}>
                  {o.reference}
                </RowLink>
              ),
            },
            {
              id: 'due',
              header: 'Promised by',
              cell: (o) => (o.dueOn ? <>{o.dueOn}</> : 'No promised date'),
            },
            { id: 'needed', header: 'Needs', right: true, cell: (o) => o.needed },
            { id: 'state', header: 'Stands', cell: (o) => <Standing order={o} unit={unit} /> },
          ]}
        />
      </div>
      {item.notLinked.length > 0 && (
        <div>
          <Typography variant="subtitle1" component="h3">
            On order, but not linked to any customer order
          </Typography>
          <Typography variant="body2" color="textSecondary" sx={{ mb: 3 }}>
            Not counted as coming until a person links it on the customer order’s page.
          </Typography>
          <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none', display: 'grid', gap: 2 }}>
            {item.notLinked.map((p) => (
              <Typography key={p.reference} component="li" variant="body2">
                <Link to={`/procurement/${p.purchaseId}`}>{p.reference}</Link> from {p.vendorName},{' '}
                {withUnit(p.quantity, unit)} still to come
              </Typography>
            ))}
          </Box>
        </div>
      )}
    </Box>
  )
}

function Standing({ order, unit }: { order: ItemOrder; unit: string | null }) {
  const states: Record<ItemOrder['status'], [ChipKind, string]> = {
    short: ['danger', `Short ${withUnit(order.short, unit)}`],
    coming: ['info', `Waiting for ${withUnit(order.coming, unit)}`],
    ready: ['success', 'In hand'],
  }
  const [kind, label] = states[order.status]
  return <StatusChip kind={kind} label={label} />
}
