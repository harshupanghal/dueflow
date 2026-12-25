import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TableCell from '@mui/material/TableCell'
import TableRow from '@mui/material/TableRow'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { money } from '../../components/money'
import { QuietButton } from '../../components/QuietButton'
import { Detail } from '../../components/RowLink'
import { StatusChip } from '../../components/StatusChip'
import { CasePicker } from './CasePicker'
import { SplitForm } from './SplitForm'
import { SplitShares } from './SplitShares'
import { MATCH_CHIP_KIND, MATCH_LABELS } from './types'
import type { PaymentTransaction, SplitPart } from './types'

interface Props {
  txn: PaymentTransaction
  busy: boolean
  onResolve: (caseId: string | null) => void
  onSplit: (parts: SplitPart[]) => Promise<unknown>
}

function candidates(txn: PaymentTransaction): { caseId: string; caseNumber: string }[] {
  const ids = txn.match.comparedValues.candidateCaseIds?.split(',') ?? []
  const numbers = txn.match.comparedValues.candidateCases?.split(',') ?? []
  return ids.map((caseId, i) => ({ caseId, caseNumber: numbers[i] ?? caseId }))
}

export function PaymentTransactionRow({ txn, busy, onResolve, onSplit }: Props) {
  const [open, setOpen] = useState<'assign' | 'split' | null>(null)
  const toggle = (form: 'assign' | 'split') => setOpen((now) => (now === form ? null : form))
  const shares = txn.match.allocations ?? []
  const resolvable = txn.direction === 'credit'

  return (
    <>
      <TableRow data-testid="transaction-row" hover sx={{ '& > td': { verticalAlign: 'middle' } }}>
        <TableCell sx={{ overflowWrap: 'anywhere' }}>
          <strong>{txn.reference ?? 'No reference'}</strong>
        </TableCell>
        <TableCell data-label="Date" sx={{ whiteSpace: 'nowrap' }}>
          {txn.date}
        </TableCell>
        <TableCell data-label="Amount" align="right" sx={{ whiteSpace: 'nowrap', fontWeight: 500 }}>
          {money(txn.amount)}
          <Detail>{txn.direction === 'credit' ? 'received' : 'paid out'}</Detail>
        </TableCell>
        <TableCell data-label="Match">
          {resolvable && (
            <StatusChip
              kind={MATCH_CHIP_KIND[txn.match.status]}
              label={MATCH_LABELS[txn.match.status]}
            />
          )}
        </TableCell>
        <TableCell sx={{ gridColumn: '1 / -1' }}>
          {resolvable && (
            <Stack spacing={1}>
              {shares.length > 0 && <SplitShares match={txn.match} />}
              {txn.match.status === 'ambiguous' && (
                <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap' }}>
                  {candidates(txn).map((c) => (
                    <Button
                      key={c.caseId}
                      size="small"
                      variant="outlined"
                      disabled={busy}
                      onClick={() => onResolve(c.caseId)}
                    >
                      {c.caseNumber}
                    </Button>
                  ))}
                </Stack>
              )}
              <Stack
                direction="row"
                spacing={1}
                sx={{ alignItems: 'center', ml: txn.match.caseId ? 0 : -2.5 }}
              >
                {txn.match.caseId && <Link to={`/cases/${txn.match.caseId}`}>Open case</Link>}
                <Button
                  size="small"
                  data-testid={`resolve-toggle-${txn.transactionId}`}
                  onClick={() => toggle('assign')}
                  disabled={busy}
                >
                  {txn.match.caseId ? 'Reassign' : 'Assign a case'}
                </Button>
                <Button
                  size="small"
                  data-testid={`split-toggle-${txn.transactionId}`}
                  onClick={() => toggle('split')}
                  disabled={busy}
                >
                  {shares.length > 0 ? 'Change split' : 'Split'}
                </Button>
                {(txn.match.caseId || shares.length > 0) && (
                  <QuietButton disabled={busy} onClick={() => onResolve(null)}>
                    Clear match
                  </QuietButton>
                )}
              </Stack>
              {open === 'assign' && (
                <CasePicker
                  disabled={busy}
                  onPick={(caseId) => {
                    setOpen(null)
                    onResolve(caseId)
                  }}
                />
              )}
            </Stack>
          )}
        </TableCell>
      </TableRow>
      {open === 'split' && (
        <TableRow>
          <TableCell colSpan={5}>
            <SplitForm
              start={shares.length > 0 ? shares : candidates(txn)}
              busy={busy}
              onSave={async (parts) => {
                if (await onSplit(parts)) setOpen(null)
              }}
            />
          </TableCell>
        </TableRow>
      )}
    </>
  )
}
