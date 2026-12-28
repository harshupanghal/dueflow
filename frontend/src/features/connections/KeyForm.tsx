import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import type { ConnectionKind, Connections } from '../../api/useConnections'
import { ErrorLine, Field } from '../../components/Field'
import { KINDS } from './kinds'

interface Props {
  kind: ConnectionKind
  onConnected: (view: Connections) => void
}

/** The keys of an outside account. They are tried at once, and only keys that work are kept. */
export function KeyForm({ kind, onConnected }: Props) {
  const { name, fields = [], help } = KINDS[kind]
  const { busy, error, run } = useAction()
  const [values, setValues] = useState<Record<string, string>>({})
  const complete = fields.every((f) => values[f.name]?.trim())

  async function connect(event: FormEvent) {
    event.preventDefault()
    const view = await run(() => api.post<Connections>(`/v1/connections/${kind}`, values))
    if (view) onConnected(view)
  }

  return (
    <Stack component="form" spacing={4} autoComplete="off" onSubmit={(e) => void connect(e)}>
      {help && <Typography variant="body2">{help}</Typography>}
      {fields.map((f) => (
        <Field
          key={f.name}
          label={f.label}
          testId={`key-${f.name}`}
          type={f.secret ? 'password' : 'text'}
          autoComplete={f.secret ? 'new-password' : 'off'}
          helperText={f.hint}
          value={values[f.name] ?? ''}
          onChange={(e) => setValues((now) => ({ ...now, [f.name]: e.target.value }))}
        />
      ))}
      <Button type="submit" variant="contained" data-testid="key-save" disabled={busy || !complete}>
        {busy ? `Asking ${name}…` : `Connect ${name}`}
      </Button>
      <ErrorLine message={error} />
      <Typography variant="body2" color="textSecondary">
        The keys are kept encrypted and never shown again.
      </Typography>
    </Stack>
  )
}
