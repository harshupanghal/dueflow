import Typography from '@mui/material/Typography'
import { useParams } from 'react-router-dom'
import { ErrorLine } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { PaymentStatementDetail } from '../features/payments/PaymentStatementDetail'
import { usePaymentStatement } from '../features/payments/usePaymentStatement'
import { BackLink } from '../components/BackLink'

export default function PaymentStatementPage() {
  const { statementId = '' } = useParams()
  const { detail, loading, error, resolve, split, resolving, resolveError } =
    usePaymentStatement(statementId)

  return (
    <>
      <BackLink to="/payments">All statements</BackLink>
      <ErrorLine message={error} />
      {loading && <Typography role="status">Loading…</Typography>}
      {detail && (
        <>
          <PageHeader title={detail.originalName} description={`${detail.rowCount} rows`} />
          <PaymentStatementDetail
            detail={detail}
            resolving={resolving}
            resolveError={resolveError}
            onResolve={resolve}
            onSplit={split}
          />
        </>
      )}
    </>
  )
}
