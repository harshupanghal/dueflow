import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine } from '../../components/Field'

/** Someone who only signs in with Google has no password to type: a link to their address proves
 *  that they may set one. */
export function PasswordByMail({ email }: { email: string }) {
  const [sent, setSent] = useState(false)
  const { busy, error, run } = useAction()

  async function send() {
    const done = await run(async () => {
      await api.post('/v1/auth/password-reset', { email })
      return true
    })
    if (done) setSent(true)
  }

  if (sent)
    return (
      <Alert severity="success" role="status">
        A link is on its way to {email}. Open it to set a password. Check your spam folder too.
      </Alert>
    )
  return (
    <Stack spacing={3} sx={{ alignItems: 'flex-start' }}>
      <Button
        variant="outlined"
        disabled={busy}
        data-testid="password-mail"
        onClick={() => void send()}
      >
        {busy ? 'Sending…' : 'Email me a link'}
      </Button>
      <ErrorLine message={error} />
    </Stack>
  )
}
