import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { RoleChoice } from './RoleChoice'

export function InviteForm({ onInvited }: { onInvited: () => void }) {
  const [email, setEmail] = useState('')
  const [role, setRole] = useState('accounts-executive')
  const [invited, setInvited] = useState('')
  const { busy, error, run } = useAction()

  async function send(event: FormEvent) {
    event.preventDefault()
    setInvited('')
    const sent = await run(() => api.post('/v1/invites', { email: email.trim(), role }))
    if (sent) {
      setInvited(email.trim())
      setEmail('')
      onInvited()
    }
  }

  return (
    <section aria-label="Invite someone">
      <Stack component="form" spacing={4} onSubmit={(e) => void send(e)}>
        <Field
          label="Work email"
          testId="invite-email"
          type="email"
          placeholder="name@company.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <RoleChoice value={role} onChange={setRole} />
        <Button
          type="submit"
          variant="contained"
          size="large"
          data-testid="invite-send"
          disabled={busy || email.trim() === ''}
        >
          {busy ? 'Sending…' : 'Send invite'}
        </Button>
        <Typography variant="caption" color="text.secondary">
          They get a link to set a password. It works for 7 days.
        </Typography>
        {invited && (
          <Alert severity="success" role="status">
            Invitation created for {invited}.
          </Alert>
        )}
      </Stack>
      <ErrorLine message={error} />
    </section>
  )
}
