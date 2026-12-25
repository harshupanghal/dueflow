import TableCell from '@mui/material/TableCell'
import TableFooter from '@mui/material/TableFooter'
import TableRow from '@mui/material/TableRow'
import type { ReactNode } from 'react'
import { money } from '../../components/money'
import { StatusChip } from '../../components/StatusChip'
import type { Quotation } from './types'

const NOT_STATED = 'Not stated'

function missing(count: number): string {
  return count === 1 ? '1 item missing' : `${count} items missing`
}

const ROWS: { label: string; show: (q: Quotation) => ReactNode }[] = [
  { label: 'Goods', show: (q) => money(q.goods) },
  { label: 'GST', show: (q) => money(q.tax ?? NOT_STATED) },
  { label: 'Freight and other charges', show: (q) => money(q.freight ?? NOT_STATED) },
  {
    label: 'Total',
    show: (q) => (
      <>
        {q.lowest && <StatusChip kind="success" label="Lowest" />}{' '}
        <strong>{money(q.total ?? 'Not known')}</strong>
        {q.missingItems > 0 && (
          <div>
            <StatusChip kind="warning" label={missing(q.missingItems)} />
          </div>
        )}
      </>
    ),
  },
  {
    label: 'Delivery',
    show: (q) => (q.deliveryDays === null ? NOT_STATED : `${q.deliveryDays} days`),
  },
  {
    label: 'Valid until',
    show: (q) => q.validUntil ?? NOT_STATED,
  },
]

export function ComparisonTotals({ quotations }: { quotations: Quotation[] }) {
  return (
    <TableFooter sx={{ '& td, & th': { color: 'text.primary', fontSize: 'body2.fontSize' } }}>
      {ROWS.map(({ label, show }) => (
        <TableRow key={label} data-testid="comparison-total">
          <TableCell component="th" scope="row">
            {label}
          </TableCell>
          {quotations.map((q) => (
            <TableCell key={q.quotationId} align="right">
              {show(q)}
            </TableCell>
          ))}
        </TableRow>
      ))}
    </TableFooter>
  )
}
