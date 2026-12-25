import Box from '@mui/material/Box'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { reasonText } from '../../components/orderReasons'
import { Records } from '../../components/Records'
import { Detail, RowLink } from '../../components/RowLink'
import { StatusIcon } from '../../components/StatusChip'
import type { Column, View } from '../../components/useRows'
import type { OrderList, OrderSummary } from './types'
import { STATES } from './words'

type Kind = OrderSummary['reasons'][number]['kind']

const held = (label: string, id: string, ...kinds: Kind[]): View<OrderSummary> => ({
  id,
  label,
  match: (o) => o.reasons.some((r) => kinds.includes(r.kind)),
})

/** What a person asks this list: which promises are late, and what each part of the shop holds up. */
const VIEWS: View<OrderSummary>[] = [
  held('Past the promised date', 'late', 'dispatch-overdue', 'delivery-unconfirmed'),
  held('Material short', 'material', 'material-short'),
  held('Supplier late', 'supplier', 'supply-overdue', 'supply-late'),
  held('Steps behind', 'steps', 'milestone-overdue', 'milestone-after-due'),
  held('No machine hours', 'capacity', 'capacity-short'),
  { id: 'unknown', label: 'No promised date', match: (o) => o.state === 'unknown' },
  { id: 'nobody', label: 'Nobody responsible', match: (o) => !o.deliveredOn && !o.assignee },
]

const COLUMNS: Column<OrderSummary>[] = [
  {
    id: 'order',
    header: 'Order',
    width: '22%',
    sortBy: (o) => o.reference,
    cell: (o) => (
      <RowLink to={`/orders/${o.salesOrderId}`} detail={o.buyerName}>
        {o.reference}
      </RowLink>
    ),
  },
  { id: 'why', header: 'How it stands', width: '38%', cell: (o) => <Standing order={o} /> },
  {
    id: 'due',
    header: 'Promised by',
    sortBy: (o) => o.dueOn,
    cell: (o) => <Box sx={{ whiteSpace: 'nowrap' }}>{o.dueOn ?? 'Not recorded'}</Box>,
  },
  {
    id: 'sent',
    header: 'Items sent',
    right: true,
    cell: (o) => `${o.itemsDispatched} of ${o.itemCount}`,
  },
  {
    id: 'who',
    header: 'Responsible',
    width: '18%',
    sortBy: (o) => o.assignee?.email ?? null,
    cell: (o) => (
      <Box sx={{ overflowWrap: 'anywhere', color: o.assignee ? undefined : 'text.secondary' }}>
        {o.assignee?.email ?? 'Nobody yet'}
      </Box>
    ),
  },
]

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
      <Records
        label="Customer orders"
        rows={data?.items ?? []}
        columns={COLUMNS}
        rowKey={(o) => o.salesOrderId}
        rowTestId="order-row"
        search={{
          hint: 'Order, buyer or person',
          text: (o) => `${o.reference} ${o.buyerName} ${o.assignee?.email ?? ''}`,
        }}
        views={VIEWS}
      />
    </DataRegion>
  )
}

/** The state as an icon, then the first reason. The other reasons are on the order's page. */
function Standing({ order }: { order: OrderSummary }) {
  const [kind, label] = STATES[order.state]
  const [first, ...rest] = order.reasons
  return (
    <Box sx={{ display: 'flex', gap: 2 }}>
      <StatusIcon kind={kind} label={first ? label : ''} />
      <div>
        {order.deliveredOn
          ? `Completed on ${order.deliveredOn}`
          : first
            ? reasonText(first)
            : label}
        {rest.length > 0 && <Detail>and {rest.length} more</Detail>}
      </div>
    </Box>
  )
}
