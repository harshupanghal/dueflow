import { useParams } from 'react-router-dom'
import { ErrorLine } from '../components/Field'
import { TableSkeleton } from '../components/TableSkeleton'
import { PageHeader } from '../components/PageHeader'
import { OutdatedMatches } from '../features/payments/OutdatedMatches'
import { PaymentStatementDetail } from '../features/payments/PaymentStatementDetail'
import { usePaymentStatement } from '../features/payments/usePaymentStatement'
import { BackLink } from '../components/BackLink'

export default function PaymentStatementPage() {
  const { statementId = '' } = useParams()
  const { detail, loading, error, recheck, resolve, split, resolving, resolveError } =
    usePaymentStatement(statementId)

  return (
    <>
      <BackLink to="/payments">All statements</BackLink>
      <ErrorLine message={error} />
      {loading && <TableSkeleton />}
      {detail && (
        <>
          <PageHeader title={detail.originalName} description={`${detail.rowCount} rows`} />
          {(detail.outdated ?? 0) > 0 && (
            <OutdatedMatches count={detail.outdated!} busy={resolving} onRecheck={recheck} />
          )}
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
