import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { money } from '../../components/money'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { reasonText } from '../../components/orderReasons'
import { standingLabel } from '../../components/recordWords'
import type { Inbox } from './types'

const SHOWN = 5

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
  if (![orders, cases, receipts, purchases, records].some((list) => list.length > 0))
    return <Typography data-testid="inbox-clear">Nothing recorded is waiting for you.</Typography>
  return (
    <>
      <Group title="Customer orders" page="/orders">
        {orders.map((o) => (
          <Entry
            key={o.salesOrderId}
            to={`/orders/${o.salesOrderId}`}
            name={o.reference}
            who={o.buyerName}
          >
            {o.reasons.map(reasonText).join('. ')}
          </Entry>
        ))}
      </Group>
      <Group title="Invoice cases" page="/cases">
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
      </Group>
      <Group title="Supplier orders" page="/procurement">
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
      </Group>
      <Group title="Records" page="/records">
        {records.map((r) => (
          <Entry key={r.requiredId} to="/records" name={r.name} who={r.vendorName}>
            {standingLabel(r).label}
          </Entry>
        ))}
      </Group>
      <Group title="Bank receipts" page="/payments">
        {receipts.map((r) => (
          <Entry key={r.statementId} to={`/payments/${r.statementId}`} name={r.fileName}>
            {count(r.count, 'receipt')} without an invoice, {money(r.amount)} in all
          </Entry>
        ))}
      </Group>
    </>
  )
}

/** One page's items: the first few, and a way to the rest. Nothing waiting shows nothing. */
function Group({ title, page, children }: { title: string; page: string; children: ReactNode[] }) {
  if (children.length === 0) return null
  return (
    <Box
      component="section"
      aria-label={title}
      sx={{
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '200px minmax(0, 1fr)' },
        columnGap: 8,
        rowGap: 3,
        '& + &': { mt: 8, pt: 8, borderTop: 1, borderColor: 'divider' },
      }}
    >
      <Typography variant="subtitle1" component="h2">
        {title}{' '}
        <Box component="span" sx={{ color: 'text.secondary', fontWeight: 400 }}>
          {children.length}
        </Box>
      </Typography>
      <div>
        <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none', display: 'grid', gap: 4 }}>
          {children.slice(0, SHOWN)}
        </Box>
        {children.length > SHOWN && (
          <Typography variant="body2" sx={{ mt: 4 }}>
            <Link to={page}>All {children.length}</Link>
          </Typography>
        )}
      </div>
    </Box>
  )
}

interface EntryProps {
  to: string
  name: string
  who?: string | null
  children: ReactNode
}

function Entry({ to, name, who, children }: EntryProps) {
  return (
    <Box component="li" data-testid="inbox-entry" sx={{ overflowWrap: 'anywhere' }}>
      <Typography>
        <Link to={to}>{name}</Link>
        {who && `, ${who}`}
      </Typography>
      <Typography variant="body2" color="textSecondary">
        {children}
      </Typography>
    </Box>
  )
}
