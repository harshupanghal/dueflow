import Button from '@mui/material/Button'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { count } from '../../components/count'
import { Panel } from '../../components/Panel'
import type { Customer, Patterns } from './types'

/** Who the money comes from, who still owes it and how each customer pays. */
export function CustomersPanel({ patterns }: { patterns: Patterns }) {
  const { cash, customers, minHistory } = patterns
  return (
    <Panel>
      <section aria-labelledby="customers-title">
        <Typography id="customers-title" variant="h6" component="h2" sx={{ mb: 2 }}>
          Customers and cash
        </Typography>
        {customers.length === 0 ? (
          <Typography data-testid="customers-none">
            No invoice case yet. Figures appear once a case has a confirmed invoice total.
          </Typography>
        ) : (
          <>
            <Typography data-testid="cash-line" sx={{ mb: 2 }}>
              {cash.outstanding} is outstanding, {cash.outstandingByAge['90+'] ?? '0.00'} of it for
              more than 90 days. <Link to="/payments">See what is owed</Link>
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 3, maxWidth: '75ch' }}>
              From every case and bank statement in DueFlow, confirmed invoice totals only. The
              usual time to pay is the middle one of all fully paid invoices, shown from{' '}
              {minHistory} on.
            </Typography>
            <TableContainer>
              <Table size="small" aria-labelledby="customers-title">
                <TableHead>
                  <TableRow>
                    <TableCell>Customer</TableCell>
                    <TableCell align="right">Invoiced</TableCell>
                    <TableCell align="right">Outstanding</TableCell>
                    <TableCell>Usual time to pay</TableCell>
                    <TableCell>Invoices with exceptions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {customers.map((c) => (
                    <CustomerRows key={c.buyerId} customer={c} />
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </>
        )}
      </section>
    </Panel>
  )
}

function Money({ amount, share }: { amount: string; share: string | null }) {
  return (
    <TableCell align="right">
      {amount}
      <Typography variant="body2" color="text.secondary">
        {share !== null && `${share}% of all`}
      </Typography>
    </TableCell>
  )
}

function CustomerRows({ customer: c }: { customer: Customer }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <TableRow data-testid="customer" sx={{ verticalAlign: 'top' }}>
        <TableCell sx={{ minWidth: 150 }}>
          {c.name}
          <Typography variant="body2" color="text.secondary">
            {c.unknownTotals > 0 && `${count(c.unknownTotals, 'case')} without a confirmed total`}
          </Typography>
          <Button
            size="small"
            aria-expanded={open}
            aria-label={`${open ? 'Hide' : 'Show'} invoices of ${c.name}`}
            onClick={() => setOpen(!open)}
            sx={{ px: 0 }}
          >
            {open ? 'Hide' : 'Show'} {count(c.invoices.length, 'case')}
          </Button>
        </TableCell>
        <Money amount={c.invoiced} share={c.invoicedShare} />
        <Money amount={c.outstanding} share={c.outstandingShare} />
        <TableCell sx={{ minWidth: 140 }}>
          {c.typicalDaysToPay === null ? 'Too little history' : `${c.typicalDaysToPay} days`}
          <Typography variant="body2" color="text.secondary">
            {count(c.paidCount, 'paid invoice')}
          </Typography>
        </TableCell>
        <TableCell sx={{ minWidth: 120 }}>
          {c.checked === 0 ? 'None checked' : `${c.withExceptions} of ${c.checked} checked`}
        </TableCell>
      </TableRow>
      {open && c.invoices.map((i) => <InvoiceRow key={i.caseId} invoice={i} />)}
    </>
  )
}

function InvoiceRow({ invoice: i }: { invoice: Customer['invoices'][number] }) {
  return (
    <TableRow data-testid="customer-invoice" sx={{ bgcolor: 'background.default' }}>
      <TableCell>
        <Link to={`/cases/${i.caseId}`}>{i.caseNumber}</Link>
        {i.invoiceNumber && `, ${i.invoiceNumber}`}
      </TableCell>
      <TableCell align="right">{i.total ?? 'not confirmed'}</TableCell>
      <TableCell align="right">{i.outstanding ?? 'not known'}</TableCell>
      <TableCell>{i.daysToPay === null ? '' : `paid after ${count(i.daysToPay, 'day')}`}</TableCell>
      <TableCell>{i.exceptions > 0 && count(i.exceptions, 'exception')}</TableCell>
    </TableRow>
  )
}
