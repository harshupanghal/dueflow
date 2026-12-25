import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TableCell from '@mui/material/TableCell'
import TableRow from '@mui/material/TableRow'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { money } from '../../components/money'
import { QuietButton } from '../../components/QuietButton'
import { StatusChip } from '../../components/StatusChip'
import { CasePicker } from './CasePicker'
import { SplitForm } from './SplitForm'
import { SplitShares } from './SplitShares'
import { MATCH_CHIP_KIND } from './types'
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
        <TableCell>{txn.date}</TableCell>
        <TableCell align="right">{money(txn.amount)}</TableCell>
        <TableCell sx={{ textTransform: 'capitalize' }}>{txn.direction}</TableCell>
        <TableCell>{txn.reference ?? '—'}</TableCell>
        <TableCell>
          <StatusChip kind={MATCH_CHIP_KIND[txn.match.status]} label={txn.match.status} />
        </TableCell>
        <TableCell>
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
              <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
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
          <TableCell colSpan={6}>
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
