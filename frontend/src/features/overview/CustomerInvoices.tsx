import { count } from '../../components/count'
import { DataTable } from '../../components/DataTable'
import { money } from '../../components/money'
import { RowLink } from '../../components/RowLink'
import type { Column } from '../../components/useRows'
import type { Customer } from './types'

type Invoice = Customer['invoices'][number]

const COLUMNS: Column<Invoice>[] = [
  {
    id: 'case',
    header: 'Case',
    cell: (i) => (
      <RowLink to={`/cases/${i.caseId}`} detail={i.invoiceNumber}>
        {i.caseNumber}
      </RowLink>
    ),
  },
  {
    id: 'total',
    header: 'Invoiced',
    right: true,
    cell: (i) => money(i.total ?? 'not confirmed'),
  },
  {
    id: 'outstanding',
    header: 'Outstanding',
    right: true,
    cell: (i) => money(i.outstanding ?? 'not known'),
  },
  {
    id: 'paid',
    header: 'Paid',
    cell: (i) => (i.daysToPay === null ? null : `paid after ${count(i.daysToPay, 'day')}`),
  },
  {
    id: 'exceptions',
    header: 'Checks',
    cell: (i) => (i.exceptions > 0 ? count(i.exceptions, 'exception') : null),
  },
]

/** The invoices behind one customer's figures. */
export function CustomerInvoices({ customer }: { customer: Customer }) {
  return (
    <DataTable
      label={`Invoices of ${customer.name}`}
      rows={customer.invoices}
      columns={COLUMNS}
      rowKey={(i) => i.caseId}
      rowTestId="customer-invoice"
    />
  )
}
