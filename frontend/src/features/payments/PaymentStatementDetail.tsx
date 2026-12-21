import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { ErrorLine } from '../../components/Field'
import { PaymentTransactionRow } from './PaymentTransactionRow'
import type { PaymentStatementDetail as Detail } from './types'

interface Props {
  detail: Detail
  resolving: boolean
  resolveError: string | null
  onResolve: (transactionId: string, caseId: string | null) => void
}

export function PaymentStatementDetail({ detail, resolving, resolveError, onResolve }: Props) {
  return (
    <div>
      <ErrorLine message={resolveError} />
      <TableContainer>
        <Table size="small" aria-label="Transactions">
          <TableHead>
            <TableRow>
              {['Date', 'Amount', 'Direction', 'Reference', 'Match', 'Case'].map((name) => (
                <TableCell key={name}>{name}</TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {detail.transactions.map((txn) => (
              <PaymentTransactionRow
                key={txn.transactionId}
                txn={txn}
                busy={resolving}
                onResolve={(caseId) => onResolve(txn.transactionId, caseId)}
              />
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </div>
  )
}
