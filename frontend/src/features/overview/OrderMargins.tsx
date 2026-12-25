import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { count } from '../../components/count'
import { money } from '../../components/money'
import { Records } from '../../components/Records'
import { Detail, RowLink } from '../../components/RowLink'
import { SectionHeader } from '../../components/SectionHeader'
import type { Column } from '../../components/useRows'
import type { Margins } from './types'
import { LEFT_OUT } from './words'

type Margin = Margins['orders'][number]

const COLUMNS: Column<Margin>[] = [
  {
    id: 'order',
    header: 'Order',
    width: '32%',
    sortBy: (m) => m.reference,
    cell: (m) => (
      <RowLink to={`/orders/${m.salesOrderId}`} detail={m.buyerName}>
        {m.reference}
      </RowLink>
    ),
  },
  {
    id: 'material',
    header: 'Material',
    right: true,
    sortBy: (m) => Number(m.material),
    cell: (m) => (
      <>
        {money(m.material)}
        {m.materialShare !== null && <Detail>{m.materialShare}%</Detail>}
      </>
    ),
  },
  {
    id: 'invoiced',
    header: 'Invoiced',
    right: true,
    sortBy: (m) => Number(m.invoiced),
    cell: (m) => money(m.invoiced),
  },
  {
    id: 'left',
    header: 'Left',
    right: true,
    sortBy: (m) => Number(m.left),
    cell: (m) => money(m.left),
  },
]

/** What the bought material of an order cost against what it was invoiced for. */
export function OrderMargins({ margins }: { margins: Margins }) {
  return (
    <section aria-labelledby="margins-title">
      <SectionHeader
        id="margins-title"
        title="Bought material against the invoice"
        hint="Quantities from the order’s material list at the last purchase-order price, against the invoices’ value before tax. Labour, overhead, freight and waste are not in DueFlow, so what is left is not profit."
      />
      {margins.orders.length === 0 ? (
        <Typography color="textSecondary" data-testid="margins-none">
          No order has everything this needs yet.
        </Typography>
      ) : (
        <Records
          label="Bought material against the invoice"
          rows={margins.orders}
          columns={COLUMNS}
          rowKey={(m) => m.salesOrderId}
          rowTestId="order-margin"
          search={{ hint: 'Order or buyer', text: (m) => `${m.reference} ${m.buyerName}` }}
          pageSize={10}
        />
      )}
      {margins.leftOut.length > 0 && (
        <Box sx={{ mt: 8 }}>
          <Typography variant="subtitle1" component="h3" sx={{ mb: 2 }}>
            Orders left out
          </Typography>
          {margins.leftOut.map((group) => (
            <LeftOut key={group.reason} group={group} />
          ))}
        </Box>
      )}
    </section>
  )
}

/** Why orders are missing from the table: the reason and how many; the orders open under it. */
function LeftOut({ group }: { group: Margins['leftOut'][number] }) {
  return (
    <Box
      component="details"
      data-testid="margin-left-out"
      sx={{ borderTop: 1, borderColor: 'divider', py: 2.5 }}
    >
      <Box component="summary" sx={{ cursor: 'pointer', fontSize: '0.875rem' }}>
        {LEFT_OUT[group.reason]}
        <Box component="span" sx={{ color: 'text.secondary' }}>
          , {count(group.orders.length, 'order')}
        </Box>
      </Box>
      <Typography variant="body2" component="div" sx={{ mt: 2, columns: { sm: 2, lg: 3 } }}>
        {group.orders.map((o) => (
          <Box key={o.salesOrderId} sx={{ breakInside: 'avoid', py: 0.5 }}>
            <Link to={`/orders/${o.salesOrderId}`}>{o.reference}</Link>, {o.buyerName}
          </Box>
        ))}
      </Typography>
    </Box>
  )
}
