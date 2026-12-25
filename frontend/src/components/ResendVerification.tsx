import Button from '@mui/material/Button'
import { useState } from 'react'
import { api } from '../api/client'
import { useAction } from '../api/useAction'
import { ErrorLine } from './Field'

/** "Send a new link" for an address that has not been verified; the old link stops working. */
export function ResendVerification({ email }: { email: string }) {
  const { busy, error, run } = useAction()
  const [sent, setSent] = useState(false)

  async function resend() {
    const done = await run(async () => {
      await api.post('/v1/auth/verify-email/resend', { email })
      return true
    })
    if (done) setSent(true)
  }

  if (sent)
    return (
      <p role="status" data-testid="resend-sent">
        If that address is waiting to be verified, a new link is on its way. Check spam too.
      </p>
    )
  return (
    <>
      <ErrorLine message={error} />
      <Button
        variant="outlined"
        sx={{ mt: 3 }}
        onClick={() => void resend()}
        disabled={busy || !email}
        data-testid="resend-verification"
      >
        {busy ? 'Sending…' : 'Send a new verification link'}
      </Button>
    </>
  )
}
