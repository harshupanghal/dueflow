import Box from '@mui/material/Box'
import type { ReactNode } from 'react'
import type { Receivables } from '../../api/types'
import { count } from '../../components/count'
import { money } from '../../components/money'
import { PaymentStatusChip } from '../../components/PaymentStatusChip'
import { Records } from '../../components/Records'
import { Detail, RowLink } from '../../components/RowLink'
import type { Column } from '../../components/useRows'

type Item = Receivables['items'][number]

// Money sorts by its size; what is shown is always the backend's own text.
const size = (amount: string | null) => (amount === null ? null : Number(amount))

const COLUMNS: Column<Item>[] = [
  {
    id: 'case',
    header: 'Case',
    width: '22%',
    sortBy: (i) => i.buyerName,
    cell: (i) => (
      <RowLink to={`/cases/${i.caseId}`} detail={i.buyerName}>
        {i.caseNumber}
      </RowLink>
    ),
  },
  {
    id: 'invoice',
    header: 'Invoice',
    sortBy: (i) => i.invoiceDate,
    cell: (i) => (
      <>
        {i.invoiceNumber ?? 'Not known'}
        {i.invoiceDate && <Detail>{i.invoiceDate}</Detail>}
      </>
    ),
  },
  {
    id: 'status',
    header: 'Status',
    cell: (i) => <PaymentStatusChip status={i.status} />,
  },
  {
    id: 'age',
    header: 'Since invoice',
    right: true,
    sortBy: (i) => i.ageDays,
    cell: (i) => (i.ageDays === null ? null : count(i.ageDays, 'day')),
  },
  {
    id: 'outstanding',
    header: 'Outstanding',
    right: true,
    sortBy: (i) => size(i.outstanding),
    cell: (i) =>
      i.outstanding && (
        <Box component="span" sx={{ fontWeight: 600 }}>
          {money(i.outstanding)}
        </Box>
      ),
  },
  {
    id: 'total',
    header: 'Invoice total',
    right: true,
    sortBy: (i) => size(i.invoiceTotal),
    cell: (i) => i.invoiceTotal && money(i.invoiceTotal),
  },
  {
    id: 'received',
    header: 'Received',
    right: true,
    sortBy: (i) => size(i.received),
    cell: (i) => (
      <>
        {money(i.received)}
        {i.adjusted !== '0.00' && <Detail>and {money(i.adjusted)} deducted</Detail>}
      </>
    ),
  },
]

/** Every case with what is still owed on it, longest-owed first until a person orders it anew. */
export function ReceivablesTable({ items, filter }: { items: Item[]; filter: ReactNode }) {
  return (
    <Records
      label="What each case owes"
      rows={items}
      columns={COLUMNS}
      rowKey={(i) => i.caseId}
      rowTestId="receivable-row"
      filters={filter}
      search={{
        hint: 'Case, buyer or invoice',
        text: (i) => `${i.caseNumber} ${i.buyerName} ${i.invoiceNumber ?? ''}`,
      }}
    />
  )
}
