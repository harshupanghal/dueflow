import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { count } from '../../components/count'
import { EmptyState } from '../../components/EmptyState'
import { Figures } from '../../components/Figures'
import { money } from '../../components/money'
import { Records } from '../../components/Records'
import { Detail, RowLink } from '../../components/RowLink'
import { SidePanel } from '../../components/SidePanel'
import type { Column, View } from '../../components/useRows'
import { CustomerInvoices } from './CustomerInvoices'
import type { Customer, Patterns } from './types'

const VIEWS: View<Customer>[] = [
  { id: 'owing', label: 'Owes money', match: (c) => Number(c.outstanding) > 0 },
  { id: 'exceptions', label: 'Had exceptions', match: (c) => c.withExceptions > 0 },
  { id: 'unknown', label: 'Total not confirmed', match: (c) => c.unknownTotals > 0 },
]

/** Who the money comes from, who still owes it and how each customer pays. */
export function CustomersPanel({ patterns }: { patterns: Patterns }) {
  const { cash, customers, minHistory } = patterns
  const [opened, setOpened] = useState<Customer | null>(null)
  const [open, setOpen] = useState(false)
  const whole = patterns.period.name === 'all'
  if (customers.length === 0)
    return (
      <EmptyState
        icon="team"
        testId="customers-none"
        title={whole ? 'No invoice case yet.' : 'No invoice is dated in this period.'}
        hint={
          whole
            ? 'Figures appear once a case has a confirmed invoice total.'
            : 'Choose a longer period to see more.'
        }
      />
    )
  const columns: Column<Customer>[] = [
    {
      id: 'customer',
      header: 'Customer',
      width: '28%',
      sortBy: (c) => c.name,
      cell: (c) => (
        <RowLink
          ariaLabel={`Show invoices of ${c.name}`}
          detail={
            c.unknownTotals > 0
              ? `${count(c.unknownTotals, 'case')} without a confirmed total`
              : count(c.invoices.length, 'case')
          }
          onOpen={() => {
            setOpened(c)
            setOpen(true)
          }}
        >
          {c.name}
        </RowLink>
      ),
    },
    {
      id: 'invoiced',
      header: 'Invoiced',
      right: true,
      sortBy: (c) => Number(c.invoiced),
      cell: (c) => <Money amount={c.invoiced} share={c.invoicedShare} />,
    },
    {
      id: 'outstanding',
      header: 'Outstanding',
      right: true,
      sortBy: (c) => Number(c.outstanding),
      cell: (c) => <Money amount={c.outstanding} share={c.outstandingShare} />,
    },
    {
      id: 'days',
      header: 'Usual time to pay',
      sortBy: (c) => (c.typicalDaysToPay === null ? null : Number(c.typicalDaysToPay)),
      cell: (c) => (
        <>
          {c.typicalDaysToPay === null ? 'Too little history' : `${c.typicalDaysToPay} days`}
          <Detail>{count(c.paidCount, 'paid invoice')}</Detail>
        </>
      ),
    },
    {
      id: 'exceptions',
      header: 'Invoices with exceptions',
      sortBy: (c) => (c.checked === 0 ? null : c.withExceptions / c.checked),
      cell: (c) =>
        c.checked === 0 ? 'None checked' : `${c.withExceptions} of ${c.checked} checked`,
    },
  ]
  return (
    <section aria-label="Customers and cash">
      <Figures
        figures={[
          { label: 'Outstanding', value: money(cash.outstanding) },
          { label: 'Over 90 days', value: money(cash.outstandingByAge['90+'] ?? '0.00') },
          { label: 'Received', value: money(cash.received) },
        ]}
      />
      <Typography variant="body2" color="textSecondary" sx={{ mt: 3, mb: 8, maxWidth: '75ch' }}>
        These three are as of today. The table counts the invoices dated in the period, confirmed
        totals only, and what is still due on them. The usual time to pay is the middle one of all
        fully paid invoices, shown from {minHistory} on.{' '}
        <Link to="/payments">See what is owed</Link>
      </Typography>
      <Records
        label="Customers and cash"
        rows={customers}
        columns={columns}
        rowKey={(c) => c.buyerId}
        rowTestId="customer"
        search={{ hint: 'Customer', text: (c) => c.name }}
        views={VIEWS}
      />
      <SidePanel
        roomy
        open={open}
        title={opened?.name ?? ''}
        hint={opened && count(opened.invoices.length, 'invoice case')}
        onClose={() => setOpen(false)}
      >
        {opened && <CustomerInvoices customer={opened} />}
      </SidePanel>
    </section>
  )
}

function Money({ amount, share }: { amount: string; share: string | null }) {
  return (
    <>
      {money(amount)}
      {share !== null && <Detail>{share}% of all</Detail>}
    </>
  )
}
