import Stack from '@mui/material/Stack'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ConnectedImport } from '../components/ConnectedImport'
import { EmptyState } from '../components/EmptyState'
import { ErrorLine } from '../components/Field'
import { TableSkeleton } from '../components/TableSkeleton'
import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { OutsideReceipts } from '../features/payments/OutsideReceipts'
import { PaymentStatementsTable } from '../features/payments/PaymentStatementsTable'
import { ReceivablesPanel } from '../features/payments/ReceivablesPanel'
import { UploadStatementForm } from '../features/payments/UploadStatementForm'
import { usePaymentStatements } from '../features/payments/usePaymentStatements'

export default function PaymentsPage() {
  const { items, loading, error, reload } = usePaymentStatements()
  const [uploads, setUploads] = useState(0)
  const navigate = useNavigate()
  const open = (statementId: string) => navigate(`/payments/${statementId}`)
  return (
    <>
      <PageHeader
        title="Payments"
        description="What your buyers still owe, and what they have paid."
        actions={
          <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap' }}>
            <ConnectedImport
              kind="zoho"
              title="Add from Zoho Books"
              hint="Payments your customers made, as Zoho Books has them."
              testId="zoho-receipts"
            >
              {() => <OutsideReceipts kind="zoho" monthLabel="Paid in" onAdded={open} />}
            </ConnectedImport>
            <ConnectedImport
              kind="razorpay"
              title="Add from Razorpay"
              hint="At the amount the buyer paid, before the fee. The payout in your bank statement stays unmatched."
              testId="razorpay-receipts"
            >
              {() => <OutsideReceipts kind="razorpay" monthLabel="Settled in" onAdded={open} />}
            </ConnectedImport>
          </Stack>
        }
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
                {loading && <TableSkeleton />}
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
