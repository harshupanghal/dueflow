import Box from '@mui/material/Box'
import type { ReactNode } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { money } from '../../components/money'
import { reasonText } from '../../components/orderReasons'
import { standingLabel } from '../../components/recordWords'
import { Entry, InboxGroup } from './InboxGroup'
import type { Inbox } from './types'

/** Everything that waits for a person, by the page where it is dealt with. */
export function InboxPanel() {
  const { state, data, error, reload } = useResource(() => api.get<Inbox>('/v1/insights/inbox'), [])
  return (
    <section aria-label="Needs attention">
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {data && <Groups inbox={data} />}
      </DataRegion>
    </section>
  )
}

function Groups({ inbox }: { inbox: Inbox }) {
  const { orders, cases, receipts, purchases, records } = inbox
  const selling = orders.length + cases.length > 0
  const around = purchases.length + records.length + receipts.length > 0
  if (!selling && !around)
    return (
      <EmptyState
        icon="success"
        testId="inbox-clear"
        title="Nothing recorded is waiting for you."
        hint="Late orders, open cases, overdue deliveries and records about to end appear here."
      />
    )
  const left = (
    <Column>
      <InboxGroup title="Customer orders" icon="orders" page="/orders">
        {orders.map((o) => (
          <Entry
            key={o.salesOrderId}
            to={`/orders/${o.salesOrderId}`}
            name={o.reference}
            who={o.buyerName}
            more={o.reasons.length - 1}
          >
            {o.reasons[0] && reasonText(o.reasons[0])}
          </Entry>
        ))}
      </InboxGroup>
      <InboxGroup title="Invoice cases" icon="cases" page="/cases">
        {cases.map((c) => (
          <Entry key={c.caseId} to={`/cases/${c.caseId}`} name={c.caseNumber} who={c.buyerName}>
            {[
              c.waiting === 'approval' && 'A message waits for approval',
              c.waiting === 'send-result' && 'It is not known whether the message was sent',
              ...c.issues,
            ]
              .filter(Boolean)
              .join('. ')}
          </Entry>
        ))}
      </InboxGroup>
    </Column>
  )
  const right = (
    <Column>
      <InboxGroup title="Supplier orders" icon="procurement" page="/procurement">
        {purchases.map((p) => (
          <Entry
            key={p.orderId}
            to={`/procurement/${p.purchaseId}`}
            name={p.reference}
            who={p.vendorName}
          >
            Delivery is {count(p.daysLate, 'day')} overdue
          </Entry>
        ))}
      </InboxGroup>
      <InboxGroup title="Records" icon="records" page="/records">
        {records.map((r) => (
          <Entry key={r.requiredId} to="/records" name={r.name} who={r.vendorName}>
            {standingLabel(r).label}
          </Entry>
        ))}
      </InboxGroup>
      <InboxGroup title="Bank receipts" icon="payments" page="/payments">
        {receipts.map((r) => (
          <Entry key={r.statementId} to={`/payments/${r.statementId}`} name={r.fileName}>
            {count(r.count, 'receipt')} without an invoice, {money(r.amount)} in all
          </Entry>
        ))}
      </InboxGroup>
    </Column>
  )
  return (
    <Box
      sx={{
        display: 'grid',
        columnGap: 16,
        rowGap: 10,
        gridTemplateColumns: {
          xs: 'minmax(0, 1fr)',
          lg: selling && around ? 'minmax(0, 7fr) minmax(0, 5fr)' : 'minmax(0, 1fr)',
        },
      }}
    >
      {selling && left}
      {around && right}
    </Box>
  )
}

function Column({ children }: { children: ReactNode }) {
  return <Box sx={{ display: 'grid', gap: 10, alignContent: 'start' }}>{children}</Box>
}
