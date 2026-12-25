import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import { api } from '../../api/client'
import type { CasePayments } from '../../api/types'
import { useResource } from '../../api/useResource'
import { Field } from '../../components/Field'
import { CasePicker } from './CasePicker'
import type { PaymentShare, SplitPart } from './types'

type Row = Pick<PaymentShare, 'caseId' | 'caseNumber'> & { amount?: string }

interface Props {
  /** The cases to begin with: the current split, or the cases the bank reference named. */
  start: Row[]
  busy: boolean
  onSave: (parts: SplitPart[]) => Promise<void>
}

/** Splits one receipt across cases. The person types every amount; the backend refuses parts that
 *  add up to more than was received and reports what is left over. */
export function SplitForm({ start, busy, onSave }: Props) {
  const [rows, setRows] = useState<Required<Row>[]>(() =>
    start.map((r) => ({ ...r, amount: r.amount ?? '' })),
  )
  const setAmount = (caseId: string, amount: string) =>
    setRows((old) => old.map((r) => (r.caseId === caseId ? { ...r, amount } : r)))

  return (
    <Stack spacing={2} sx={{ maxWidth: 480 }} data-testid="split-form">
      {rows.map((r) => (
        <SplitRow
          key={r.caseId}
          row={r}
          onAmount={(amount) => setAmount(r.caseId, amount)}
          onRemove={() => setRows((old) => old.filter((o) => o.caseId !== r.caseId))}
        />
      ))}
      <CasePicker
        disabled={busy}
        onPick={(caseId, caseNumber) =>
          setRows((old) =>
            old.some((r) => r.caseId === caseId)
              ? old
              : [...old, { caseId, caseNumber, amount: '' }],
          )
        }
      />
      <Button
        size="small"
        variant="contained"
        sx={{ alignSelf: 'flex-start' }}
        disabled={busy || rows.length === 0 || rows.some((r) => !r.amount.trim())}
        onClick={() => void onSave(rows.map(({ caseId, amount }) => ({ caseId, amount })))}
        data-testid="split-save"
      >
        {busy ? 'Saving…' : 'Save split'}
      </Button>
    </Stack>
  )
}

function dueText(outstanding: string | null): string {
  if (outstanding === null) return 'Invoice total not confirmed'
  if (outstanding.startsWith('-') || outstanding === '0.00') return 'Nothing is due on this case'
  return `${outstanding} is due on this case`
}

interface RowProps {
  row: Required<Row>
  onAmount: (amount: string) => void
  onRemove: () => void
}

function SplitRow({ row, onAmount, onRemove }: RowProps) {
  const { data } = useResource(
    () => api.get<CasePayments>(`/v1/cases/${row.caseId}/payments`),
    [row.caseId],
  )
  return (
    <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
      <Field
        label={`Amount for ${row.caseNumber}`}
        testId={`split-amount-${row.caseId}`}
        value={row.amount}
        helperText={data ? dueText(data.outstanding) : ' '}
        onChange={(e) => onAmount(e.target.value)}
      />
      <Button
        size="small"
        sx={{ mt: 2, flexShrink: 0 }}
        onClick={onRemove}
        aria-label={`Leave out ${row.caseNumber}`}
      >
        Leave out
      </Button>
    </Stack>
  )
}
