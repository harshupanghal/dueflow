import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { ROLE_NAMES } from './types'

export function InviteForm({ onInvited }: { onInvited: () => void }) {
  const [email, setEmail] = useState('')
  const [role, setRole] = useState('accounts-executive')
  const { busy, error, run } = useAction()

  async function send() {
    const sent = await run(() => api.post('/v1/invites', { email: email.trim(), role }))
    if (sent) {
      setEmail('')
      onInvited()
    }
  }

  return (
    <section aria-label="Invite someone">
      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center' }}>
        <Field
          label="Email to invite"
          testId="invite-email"
          type="email"
          value={email}
          sx={{ width: 300 }}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Field
          select
          label="Role"
          testId="invite-role"
          value={role}
          sx={{ width: 220 }}
          onChange={(e) => setRole(e.target.value)}
        >
          {Object.entries(ROLE_NAMES).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </Field>
        <Button
          variant="contained"
          data-testid="invite-send"
          disabled={busy || email.trim() === ''}
          onClick={() => void send()}
        >
          Send invite
        </Button>
      </Stack>
      <ErrorLine message={error} />
    </section>
  )
}
