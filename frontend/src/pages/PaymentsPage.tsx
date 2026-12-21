import Typography from '@mui/material/Typography'
import { EmptyState } from '../components/EmptyState'
import { ErrorLine } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PaymentStatementsTable } from '../features/payments/PaymentStatementsTable'
import { UploadStatementForm } from '../features/payments/UploadStatementForm'
import { usePaymentStatements } from '../features/payments/usePaymentStatements'

export default function PaymentsPage() {
  const { items, loading, error, reload } = usePaymentStatements()
  return (
    <>
      <PageHeader
        title="Payments"
        description="Upload a bank statement to reconcile incoming payments against your cases."
      />
      <Panel>
        <UploadStatementForm onUploaded={reload} />
      </Panel>
      <ErrorLine message={error} />
      {loading && <Typography role="status">Loading…</Typography>}
      {!loading && !error && items.length === 0 && (
        <EmptyState icon="file" title="No statements uploaded yet." testId="payments-empty" />
      )}
      {items.length > 0 && (
        <Panel>
          <PaymentStatementsTable items={items} />
        </Panel>
      )}
    </>
  )
}
