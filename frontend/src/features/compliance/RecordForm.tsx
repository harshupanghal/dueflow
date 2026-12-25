import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import type { RecordList } from './types'

interface Props {
  onSaved: (records: RecordList) => void
  onCancel: () => void
}

/** Names a record the company wants to hold. DueFlow does not know which ones are required. */
export function RecordForm({ onSaved, onCancel }: Props) {
  const { busy, error, run } = useAction()
  const [name, setName] = useState('')
  const [vendorName, setVendor] = useState('')
  const [remindDays, setRemind] = useState('30')

  async function save(e: FormEvent) {
    e.preventDefault()
    const body = { name, vendorName, remindDays: Number(remindDays) }
    const saved = await run(() => api.post<RecordList>('/v1/compliance/records', body))
    if (saved) onSaved(saved)
  }

  return (
    <form aria-label="Add a record" data-testid="record-form" onSubmit={(e) => void save(e)}>
      <Stack spacing={4} sx={{ maxWidth: 640, mb: 5 }}>
        <Field
          label="Record"
          testId="record-name"
          placeholder="For example: Factory licence"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <Field
          label="Supplier it belongs to"
          testId="record-vendor"
          helperText="Leave empty for your own company."
          value={vendorName}
          onChange={(e) => setVendor(e.target.value)}
        />
        <Field
          label="Remind this many days before it ends"
          testId="record-remind"
          type="number"
          required
          value={remindDays}
          onChange={(e) => setRemind(e.target.value)}
        />
        <ErrorLine message={error} />
        <Stack direction="row" spacing={2}>
          <Button
            type="submit"
            variant="contained"
            size="small"
            disabled={busy || !name.trim()}
            data-testid="record-save"
          >
            {busy ? 'Adding…' : 'Add record'}
          </Button>
          <Button size="small" disabled={busy} onClick={onCancel}>
            Cancel
          </Button>
        </Stack>
      </Stack>
    </form>
  )
}
