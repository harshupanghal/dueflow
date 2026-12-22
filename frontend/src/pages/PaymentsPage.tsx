import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { EmptyState } from '../components/EmptyState'
import { ErrorLine } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PaymentStatementsTable } from '../features/payments/PaymentStatementsTable'
import { ReceivablesPanel } from '../features/payments/ReceivablesPanel'
import { UploadStatementForm } from '../features/payments/UploadStatementForm'
import { usePaymentStatements } from '../features/payments/usePaymentStatements'

export default function PaymentsPage() {
  const { items, loading, error, reload } = usePaymentStatements()
  const [uploads, setUploads] = useState(0)
  return (
    <>
      <PageHeader
        title="Payments"
        description="What your buyers still owe, and the bank statements that show what they paid."
      />
      <Panel>
        <ReceivablesPanel refresh={uploads} />
      </Panel>
      <Panel>
        <UploadStatementForm
          onUploaded={() => {
            reload()
            setUploads((n) => n + 1)
          }}
        />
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
