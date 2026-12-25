import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import type { Receivables } from '../../api/types'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { PAYMENT_STATUS, PaymentStatusChip } from '../../components/PaymentStatusChip'
import type { PaymentStatus } from '../../components/PaymentStatusChip'
import { ReceivablesSummary } from './ReceivablesSummary'

const FILTERS: PaymentStatus[] = [
  'unpaid',
  'part-paid',
  'overpaid',
  'paid',
  'settled',
  'total-unknown',
]

/** What every case is owed and for how long, longest-owed first. Age is days since the invoice
 *  date (elapsed time, not a due date), shown only while money is still due. `refresh` changes
 *  after each statement upload: new credits change what is owed. */
export function ReceivablesPanel({ refresh = 0 }: { refresh?: number }) {
  const [status, setStatus] = useState<PaymentStatus | ''>('')
  const { state, data, error, reload } = useResource(
    () => api.get<Receivables>(`/v1/payments/receivables${status ? `?status=${status}` : ''}`),
    [status, refresh],
  )
  const content = data && (
    <>
      <ReceivablesSummary summary={data.summary} />
      <ToggleButtonGroup
        exclusive
        size="small"
        value={status}
        onChange={(_, value: PaymentStatus | '' | null) => setStatus(value ?? '')}
        aria-label="Show cases by payment status"
        sx={{ mt: 5, flexWrap: 'wrap', '& .MuiToggleButton-root': { textTransform: 'none' } }}
      >
        <ToggleButton value="">All ({totalCount(data)})</ToggleButton>
        {FILTERS.map((s) => (
          <ToggleButton key={s} value={s} data-testid={`receivables-filter-${s}`}>
            {PAYMENT_STATUS[s].label} ({data.summary.counts[s] ?? 0})
          </ToggleButton>
        ))}
      </ToggleButtonGroup>
      {data.items.length === 0 ? (
        <EmptyState
          icon="file"
          testId="receivables-empty"
          title={status ? 'No case has this payment status.' : 'No cases yet.'}
        />
      ) : (
        <ReceivablesTable items={data.items} />
      )}
    </>
  )
  return (
    <section aria-labelledby="receivables-heading" data-testid="receivables-panel">
      <Typography id="receivables-heading" variant="h6" component="h2" sx={{ mb: 4 }}>
        Receivables
      </Typography>
      {/* An empty item list still shows the totals and filters, so it is content, not "empty". */}
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={content}>
        {content}
      </DataRegion>
    </section>
  )
}

function totalCount(data: Receivables): number {
  return Object.values(data.summary.counts).reduce((a, b) => a + b, 0)
}

function ReceivablesTable({ items }: { items: Receivables['items'] }) {
  return (
    <TableContainer sx={{ mt: 4, overflowX: 'auto' }}>
      <Table
        size="small"
        data-testid="receivables-table"
        sx={{ '& td, & th': { whiteSpace: 'nowrap' } }}
      >
        <TableHead>
          <TableRow>
            <TableCell>Case</TableCell>
            <TableCell>Buyer</TableCell>
            <TableCell>Invoice</TableCell>
            <TableCell>Status</TableCell>
            <TableCell align="right">Outstanding</TableCell>
            <TableCell align="right">Days since invoice</TableCell>
            <TableCell align="right">Invoice total</TableCell>
            <TableCell align="right">Received</TableCell>
            <TableCell align="right">Deductions</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {items.map((i) => (
            <TableRow key={i.caseId} hover data-testid="receivable-row">
              <TableCell>
                <Link to={`/cases/${i.caseId}`}>{i.caseNumber}</Link>
              </TableCell>
              <TableCell>{i.buyerName}</TableCell>
              <TableCell>
                {i.invoiceNumber ?? '—'}
                {i.invoiceDate && (
                  <Typography variant="body2" color="text.secondary">
                    {i.invoiceDate}
                  </Typography>
                )}
              </TableCell>
              <TableCell>
                <PaymentStatusChip status={i.status} />
              </TableCell>
              <TableCell align="right">{i.outstanding ?? '—'}</TableCell>
              <TableCell align="right">{i.ageDays ?? '—'}</TableCell>
              <TableCell align="right">{i.invoiceTotal ?? '—'}</TableCell>
              <TableCell align="right">{i.received}</TableCell>
              <TableCell align="right">{i.adjusted}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
