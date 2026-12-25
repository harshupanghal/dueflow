import Button from '@mui/material/Button'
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
      <AuthLayout
        title="This link does not work"
        outcome="danger"
        hint={
          <span role="alert">
            This link has no invitation token. Open the link in your invitation again, or ask for a
            new one.
          </span>
        }
      />
    )
  }
  if (email) {
    return (
      <AuthLayout
        title="You are in"
        outcome="success"
        hint={
          <span role="status" data-testid="join-done">
            You have joined as {email}.
          </span>
        }
      >
        <Button component={Link} to="/login" variant="contained" size="large" fullWidth>
          Sign in
        </Button>
      </AuthLayout>
    )
  }
  return (
    <AuthLayout title="Join the workspace" hint="Choose a password to finish your account.">
      <form onSubmit={(e) => void join(e)} data-testid="join-form">
        <PasswordField
          label="Password"
          testId="join-password"
          autoComplete="new-password"
          value={password}
          onChange={setPassword}
        />
        <ErrorLine message={error} />
        <Button
          size="large"
          fullWidth
          sx={{ mt: 5 }}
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
