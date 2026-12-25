import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import type { InvitePreview } from '../api/types'
import { ErrorLine } from './Field'
import { GoogleSignIn } from './GoogleSignIn'
import { PasswordField } from './PasswordField'

interface Props {
  invite: InvitePreview
  busy: boolean
  error: string | null
  onJoin: (password?: string) => void
  onGoogle: (idToken: string) => void
}

/** One button for someone with an account; a password, or Google, for someone new. */
export function JoinForm({ invite, busy, error, onJoin, onGoogle }: Props) {
  const [password, setPassword] = useState('')
  const known = invite.hasAccount

  function submit(event: FormEvent) {
    event.preventDefault()
    onJoin(known ? undefined : password)
  }

  return (
    <form onSubmit={submit} data-testid="join-form">
      {known ? (
        <Typography>
          You already have a DueFlow account. Your password stays the same, and your other
          workspaces are not affected.
        </Typography>
      ) : (
        <>
          <GoogleSignIn otherwise="or choose a password" onToken={onGoogle} />
          <PasswordField
            label="Password"
            testId="join-password"
            autoComplete="new-password"
            value={password}
            onChange={setPassword}
          />
        </>
      )}
      <ErrorLine message={error} />
      <Button
        size="large"
        fullWidth
        sx={{ mt: known ? 3 : 5 }}
        type="submit"
        variant="contained"
        disabled={busy || (!known && password === '')}
      >
        Join
      </Button>
    </form>
  )
}
