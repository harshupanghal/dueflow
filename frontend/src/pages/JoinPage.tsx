import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { useAction } from '../api/useAction'
import { PasswordField } from '../components/PasswordField'
import { AuthLayout } from '../components/AuthLayout'
import { ErrorLine } from '../components/Field'

/** The invitation link lands here: choosing a password creates the account in that workspace. */
export default function JoinPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [password, setPassword] = useState('')
  const [email, setEmail] = useState<string | null>(null)
  const { busy, error, run } = useAction()

  async function join(event: FormEvent) {
    event.preventDefault()
    const joined = await run(() =>
      api.post<{ email: string }>('/v1/invites/accept', { token, password }),
    )
    if (joined) setEmail(joined.email)
  }

  if (!token) {
    return (
      <AuthLayout>
        <p role="alert">This link has no invitation token.</p>
      </AuthLayout>
    )
  }
  if (email) {
    return (
      <AuthLayout>
        <p role="status" data-testid="join-done">
          You have joined as {email}. <Link to="/login">Sign in</Link>.
        </p>
      </AuthLayout>
    )
  }
  return (
    <AuthLayout>
      <form onSubmit={(e) => void join(e)} data-testid="join-form">
        <Typography variant="h5" component="h1">
          Join the workspace
        </Typography>
        <PasswordField
          label="Choose a password (12 characters or more)"
          testId="join-password"
          autoComplete="new-password"
          value={password}
          onChange={setPassword}
        />
        <ErrorLine message={error} />
        <Button
          size="large"
          fullWidth
          sx={{ mt: 3 }}
          type="submit"
          variant="contained"
          disabled={busy || password === ''}
        >
          Join
        </Button>
      </form>
    </AuthLayout>
  )
}
