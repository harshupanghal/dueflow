import Button from '@mui/material/Button'
import FormControlLabel from '@mui/material/FormControlLabel'
import Radio from '@mui/material/Radio'
import RadioGroup from '@mui/material/RadioGroup'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { CaseException } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { StatusChip } from '../../components/StatusChip'

export const OUTCOME_LABELS: Record<string, string> = {
  'buyer-accepted': 'Buyer accepted it',
  'invoice-corrected': 'Invoice corrected',
  'not-an-issue': 'Not an issue',
}
const NOTE_MAX = 500

interface Props {
  exception: CaseException
  canResolve: boolean
  onChanged: () => void
}

/** How an exception ended, recorded by a person: resolve with an outcome and a note, or reopen.
 *  Nothing is sent to the buyer and the case does not move. */
export function ExceptionResolution({ exception, canResolve, onChanged }: Props) {
  const { busy, error, run } = useAction()
  const [open, setOpen] = useState(false)
  const [outcome, setOutcome] = useState('')
  const [note, setNote] = useState('')
  const path = `/v1/exceptions/${exception.exceptionId}/resolution`

  async function save() {
    const done = await run(() => api.put(path, { outcome, ...(note.trim() ? { note } : {}) }))
    if (done) {
      setOpen(false)
      onChanged()
    }
  }

  async function reopen() {
    if (await run(() => api.del(path))) onChanged()
  }

  if (exception.status === 'resolved') {
    const label = OUTCOME_LABELS[exception.resolutionOutcome ?? ''] ?? 'Resolved'
    return (
      <Stack spacing={1} sx={{ mt: 3 }} data-testid="exception-resolved">
        <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
          <StatusChip kind="success" label={`Resolved: ${label}`} />
          {canResolve && (
            <Button size="small" disabled={busy} onClick={() => void reopen()}>
              Reopen
            </Button>
          )}
        </Stack>
        {exception.resolutionNote && (
          <Typography variant="body2" color="text.secondary">
            Note: {exception.resolutionNote}
          </Typography>
        )}
        <ErrorLine message={error} />
      </Stack>
    )
  }
  if (!canResolve) return null
  if (!open)
    return (
      <Button size="small" sx={{ mt: 2 }} onClick={() => setOpen(true)} data-testid="resolve-open">
        Mark as resolved
      </Button>
    )
  return (
    <Stack spacing={2} sx={{ mt: 3 }} data-testid="resolve-form">
      <Typography variant="subtitle2" id={`outcome-${exception.exceptionId}`}>
        How did it end?
      </Typography>
      <RadioGroup
        aria-labelledby={`outcome-${exception.exceptionId}`}
        value={outcome}
        onChange={(e) => setOutcome(e.target.value)}
      >
        {Object.entries(OUTCOME_LABELS).map(([value, label]) => (
          <FormControlLabel
            key={value}
            value={value}
            control={<Radio size="small" />}
            label={label}
          />
        ))}
      </RadioGroup>
      <Field
        label="Note (optional)"
        testId="resolve-note"
        multiline
        minRows={2}
        value={note}
        onChange={(e) => setNote(e.target.value)}
        helperText={`${note.length}/${NOTE_MAX}`}
        error={note.length > NOTE_MAX}
      />
      <ErrorLine message={error} />
      <Stack direction="row" spacing={2}>
        <Button
          variant="contained"
          size="small"
          disabled={busy || !outcome || note.length > NOTE_MAX}
          onClick={() => void save()}
          data-testid="resolve-save"
        >
          {busy ? 'Saving…' : 'Save'}
        </Button>
        <Button size="small" disabled={busy} onClick={() => setOpen(false)}>
          Cancel
        </Button>
      </Stack>
    </Stack>
  )
}
