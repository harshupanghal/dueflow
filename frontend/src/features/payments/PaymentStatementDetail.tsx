import Box from '@mui/material/Box'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { ErrorLine } from '../../components/Field'
import { Pager } from '../../components/Pager'
import { SearchField } from '../../components/SearchField'
import { useRows } from '../../components/useRows'
import type { View } from '../../components/useRows'
import { ViewFilter } from '../../components/ViewFilter'
import { PaymentTransactionRow } from './PaymentTransactionRow'
import type { PaymentStatementDetail as Detail, PaymentTransaction, SplitPart } from './types'

interface Props {
  detail: Detail
  resolving: boolean
  resolveError: string | null
  onResolve: (transactionId: string, caseId: string | null) => void
  onSplit: (transactionId: string, parts: SplitPart[]) => Promise<unknown>
}

const credit = (t: PaymentTransaction, ...statuses: string[]) =>
  t.direction === 'credit' && statuses.includes(t.match.status)

const VIEWS: View<PaymentTransaction>[] = [
  { id: 'open', label: 'No case yet', match: (t) => credit(t, 'unmatched', 'ambiguous') },
  { id: 'differs', label: 'Amount differs', match: (t) => credit(t, 'amount-mismatch') },
  { id: 'matched', label: 'Matched', match: (t) => credit(t, 'matched', 'split') },
  { id: 'debits', label: 'Money out', match: (t) => t.direction === 'debit' },
]

const FEW = 8

export function PaymentStatementDetail(props: Props) {
  const { detail, resolving, resolveError, onResolve, onSplit } = props
  const list = useRows({
    rows: detail.transactions,
    columns: [],
    searchText: (t) => `${t.reference ?? ''} ${t.amount} ${t.date}`,
    views: VIEWS,
    pageSize: 25,
  })
  return (
    <div>
      <ErrorLine message={resolveError} />
      {detail.transactions.length > FEW && (
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 3, mb: 4 }}>
          <Box sx={{ flex: '1 1 320px', minWidth: 0 }}>
            <ViewFilter
              label="Parts of the statement"
              total={list.total}
              options={list.views}
              value={list.view}
              onChange={list.setView}
            />
          </Box>
          <Box sx={{ ml: { sm: 'auto' }, width: { xs: '100%', sm: 'auto' } }}>
            <SearchField
              hint="Reference, amount or date"
              testId="search"
              value={list.query}
              onChange={list.setQuery}
            />
          </Box>
        </Box>
      )}
      <TableContainer className="rows">
        <Table size="small" aria-label="Transactions">
          <TableHead>
            <TableRow>
              {['Reference', 'Date', 'Amount', 'Match', 'Case'].map((name) => (
                <TableCell key={name} align={name === 'Amount' ? 'right' : undefined}>
                  {name}
                </TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {list.shown.map((txn) => (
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
      <Pager {...list} shownCount={list.shown.length} />
    </div>
  )
}
