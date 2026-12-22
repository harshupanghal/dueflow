import Box from '@mui/material/Box'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import type { CasePayments, CaseSummary } from '../../api/types'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { StatusChip } from '../../components/StatusChip'
import { outstandingText, PAYMENT_STATUS } from './paymentLabels'

/** What the bank says about this case: credits linked to it and how much is still due. The
 *  backend computes every figure; this panel only shows them. */
export function PaymentsPanel({ caseData }: { caseData: CaseSummary }) {
  const { state, data, error, reload } = useResource(
    () => api.get<CasePayments>(`/v1/cases/${caseData.caseId}/payments`),
    [caseData.caseId, caseData.contentVersion],
  )
  return (
    <section aria-labelledby="payments-heading" data-testid="payments-panel">
      <Typography id="payments-heading" variant="h6" component="h2" sx={{ mb: 4 }}>
        Payments
      </Typography>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {data && <PaymentsSummary payments={data} />}
      </DataRegion>
    </section>
  )
}

function PaymentsSummary({ payments }: { payments: CasePayments }) {
  const status = PAYMENT_STATUS[payments.status]
  const outstanding = outstandingText(payments)
  return (
    <>
      <Stack direction="row" spacing={4} useFlexGap sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
        <span data-testid="payment-status">
          <StatusChip kind={status.kind} label={status.label} />
        </span>
        {payments.invoiceTotal !== null && (
          <Typography variant="body2">Invoice total {payments.invoiceTotal}</Typography>
        )}
        <Typography variant="body2" data-testid="payment-received">
          Received {payments.received}
        </Typography>
        {outstanding && (
          <Typography variant="body2" sx={{ fontWeight: 600 }} data-testid="payment-outstanding">
            {outstanding}
          </Typography>
        )}
      </Stack>
      {payments.status === 'total-unknown' && (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
          Confirm the invoice total on the Values tab to see what is still due.
        </Typography>
      )}
      <Box sx={{ mt: 5 }}>
        {payments.payments.length === 0 ? (
          <EmptyState
            icon="audit"
            testId="case-payments-empty"
            title="No bank credit is linked to this case yet."
            hint={
              <>
                <Link to="/payments">Upload a bank statement</Link> and its credits are matched to
                cases by invoice number, or link one by hand there.
              </>
            }
          />
        ) : (
          <TableContainer sx={{ overflowX: 'auto' }}>
            <Table size="small" data-testid="case-payments-table">
              <TableHead>
                <TableRow>
                  <TableCell>Date</TableCell>
                  <TableCell>Amount</TableCell>
                  <TableCell>Bank reference</TableCell>
                  <TableCell>Statement</TableCell>
                  <TableCell>Linked by</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {payments.payments.map((p) => (
                  <TableRow key={p.transactionId} data-testid="case-payment-row">
                    <TableCell>{p.date}</TableCell>
                    <TableCell>{p.amount}</TableCell>
                    <TableCell>{p.reference ?? '—'}</TableCell>
                    <TableCell>
                      <Link to={`/payments/${p.statementId}`}>{p.statementName}</Link>
                    </TableCell>
                    <TableCell>{p.linkedBy === 'person' ? 'A person' : 'Reconciliation'}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        )}
      </Box>
    </>
  )
}
