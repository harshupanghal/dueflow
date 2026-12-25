import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import type { CaseAdjustment } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { ADJUSTMENT_LABELS } from './paymentLabels'

interface Props {
  caseId: string
  onSaved: () => void
  onCancel: () => void
}

/** Records one credit note, TDS or buyer deduction. The person types the figure; the backend
 *  checks it and works out what is still due. A refusal keeps everything typed. */
export function AdjustmentForm({ caseId, onSaved, onCancel }: Props) {
  const { busy, error, run } = useAction()
  const [kind, setKind] = useState<CaseAdjustment['kind']>('credit-note')
  const [amount, setAmount] = useState('')
  const [date, setDate] = useState('')
  const [reference, setReference] = useState('')
  const [note, setNote] = useState('')

  async function save(e: FormEvent) {
    e.preventDefault()
    const body = {
      kind,
      amount,
      date,
      ...(reference.trim() ? { reference } : {}),
      ...(note.trim() ? { note } : {}),
    }
    if (await run(() => api.post(`/v1/cases/${caseId}/adjustments`, body))) onSaved()
  }

  return (
    <Stack
      component="form"
      aria-label="Record a credit note or deduction"
      onSubmit={(e: FormEvent) => void save(e)}
      spacing={2}
      sx={{ mt: 3, maxWidth: 560 }}
      data-testid="adjustment-form"
    >
      <Typography variant="body2" color="text.secondary">
        Record only what you accept. An amount you dispute should stay outstanding.
      </Typography>
      <Field
        select
        label="Type"
        testId="adjustment-kind"
        value={kind}
        onChange={(e) => setKind(e.target.value as CaseAdjustment['kind'])}
      >
        {Object.entries(ADJUSTMENT_LABELS).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </Field>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <Field
          label="Amount"
          testId="adjustment-amount"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
        />
        <Field
          label="Date"
          type="date"
          testId="adjustment-date"
          value={date}
          slotProps={{
            inputLabel: { shrink: true },
            htmlInput: { 'data-testid': 'adjustment-date' },
          }}
          onChange={(e) => setDate(e.target.value)}
        />
      </Stack>
      <Field
        label="Reference (optional)"
        testId="adjustment-reference"
        helperText="For example the credit note number"
        value={reference}
        onChange={(e) => setReference(e.target.value)}
      />
      <Field
        label="Note (optional)"
        testId="adjustment-note"
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <ErrorLine message={error} />
      <Stack direction="row" spacing={2}>
        <Button
          type="submit"
          variant="contained"
          size="small"
          disabled={busy || !amount.trim() || !date}
          data-testid="adjustment-save"
        >
          {busy ? 'Saving…' : 'Save'}
        </Button>
        <Button size="small" disabled={busy} onClick={onCancel}>
          Cancel
        </Button>
      </Stack>
    </Stack>
  )
}
