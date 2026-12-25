import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { Link, useParams } from 'react-router-dom'
import { ErrorLine } from '../components/Field'
import { Icon } from '../components/Icon'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PaymentStatementDetail } from '../features/payments/PaymentStatementDetail'
import { usePaymentStatement } from '../features/payments/usePaymentStatement'

export default function PaymentStatementPage() {
  const { statementId = '' } = useParams()
  const { detail, loading, error, resolve, split, resolving, resolveError } =
    usePaymentStatement(statementId)

  return (
    <>
      <Button
        component={Link}
        to="/payments"
        size="small"
        startIcon={<Icon name="back" />}
        sx={{ ml: -2, mb: 2 }}
      >
        All statements
      </Button>
      <ErrorLine message={error} />
      {loading && <Typography role="status">Loading…</Typography>}
      {detail && (
        <>
          <PageHeader title={detail.originalName} description={`${detail.rowCount} rows`} />
          <Panel>
            <PaymentStatementDetail
              detail={detail}
              resolving={resolving}
              resolveError={resolveError}
              onResolve={resolve}
              onSplit={split}
            />
          </Panel>
        </>
      )}
    </>
  )
}
