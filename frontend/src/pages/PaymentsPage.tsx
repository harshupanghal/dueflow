import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { EmptyState } from '../components/EmptyState'
import { ErrorLine } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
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
        description="What your buyers still owe, and what they have paid."
      />
      <PageTabs
        label="Payments"
        tabs={[
          { id: 'owed', label: 'What is owed', content: <ReceivablesPanel refresh={uploads} /> },
          {
            id: 'statements',
            label: 'Bank statements',
            content: (
              <>
                <UploadStatementForm
                  onUploaded={() => {
                    reload()
                    setUploads((n) => n + 1)
                  }}
                />
                <ErrorLine message={error} />
                {loading && <Typography role="status">Loading…</Typography>}
                {!loading && !error && items.length === 0 && (
                  <EmptyState
                    icon="file"
                    title="No statements uploaded yet."
                    testId="payments-empty"
                  />
                )}
                {items.length > 0 && <PaymentStatementsTable items={items} />}
              </>
            ),
          },
        ]}
      />
    </>
  )
}
