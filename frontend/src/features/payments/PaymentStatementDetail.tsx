import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { ErrorLine } from '../../components/Field'
import { PaymentTransactionRow } from './PaymentTransactionRow'
import type { PaymentStatementDetail as Detail, SplitPart } from './types'

interface Props {
  detail: Detail
  resolving: boolean
  resolveError: string | null
  onResolve: (transactionId: string, caseId: string | null) => void
  onSplit: (transactionId: string, parts: SplitPart[]) => Promise<unknown>
}

export function PaymentStatementDetail({
  detail,
  resolving,
  resolveError,
  onResolve,
  onSplit,
}: Props) {
  return (
    <div>
      <ErrorLine message={resolveError} />
      <TableContainer>
        <Table size="small" aria-label="Transactions">
          <TableHead>
            <TableRow>
              {['Date', 'Amount', 'Direction', 'Reference', 'Match', 'Case'].map((name) => (
                <TableCell key={name} align={name === 'Amount' ? 'right' : undefined}>
                  {name}
                </TableCell>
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
                onSplit={(parts) => onSplit(txn.transactionId, parts)}
              />
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </div>
  )
}
