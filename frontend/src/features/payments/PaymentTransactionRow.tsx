import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TableCell from '@mui/material/TableCell'
import TableRow from '@mui/material/TableRow'
import { useState } from 'react'
import { StatusChip } from '../../components/StatusChip'
import { CasePicker } from './CasePicker'
import { MATCH_CHIP_KIND } from './types'
import type { PaymentTransaction } from './types'

interface Props {
  txn: PaymentTransaction
  busy: boolean
  onResolve: (caseId: string | null) => void
}

function candidates(txn: PaymentTransaction): { caseId: string; caseNumber: string }[] {
  const ids = txn.match.comparedValues.candidateCaseIds?.split(',') ?? []
  const numbers = txn.match.comparedValues.candidateCases?.split(',') ?? []
  return ids.map((caseId, i) => ({ caseId, caseNumber: numbers[i] ?? caseId }))
}

export function PaymentTransactionRow({ txn, busy, onResolve }: Props) {
  const [picking, setPicking] = useState(false)
  const resolvable = txn.direction === 'credit'

  return (
    <TableRow data-testid="transaction-row" hover>
      <TableCell>{txn.date}</TableCell>
      <TableCell>{txn.amount}</TableCell>
      <TableCell sx={{ textTransform: 'capitalize' }}>{txn.direction}</TableCell>
      <TableCell>{txn.reference ?? '—'}</TableCell>
      <TableCell>
        <StatusChip kind={MATCH_CHIP_KIND[txn.match.status]} label={txn.match.status} />
      </TableCell>
      <TableCell>
        {!resolvable && null}
        {resolvable && (
          <Stack spacing={1}>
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
            <Stack direction="row" spacing={1}>
              <Button
                size="small"
                data-testid={`resolve-toggle-${txn.transactionId}`}
                onClick={() => setPicking((p) => !p)}
                disabled={busy}
              >
                {txn.match.caseId ? 'Reassign' : 'Assign a case'}
              </Button>
              {txn.match.caseId && (
                <Button size="small" disabled={busy} onClick={() => onResolve(null)}>
                  Clear match
                </Button>
              )}
            </Stack>
            {picking && (
              <CasePicker
                disabled={busy}
                onPick={(caseId) => {
                  setPicking(false)
                  onResolve(caseId)
                }}
              />
            )}
          </Stack>
        )}
      </TableCell>
    </TableRow>
  )
}
