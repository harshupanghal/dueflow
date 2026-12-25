import Button from '@mui/material/Button'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { useAction } from '../api/useAction'
import { AuthLayout } from '../components/AuthLayout'
import { ErrorLine, Field } from '../components/Field'
import { PasswordField } from '../components/PasswordField'

/** Asks for a link; the emailed link comes back here with a token to choose a new password. */
export default function ResetPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [value, setValue] = useState('')
  const [done, setDone] = useState(false)
  const { busy, error, run } = useAction()

  async function submit(event: FormEvent) {
    event.preventDefault()
    const ok = await run(async () => {
      if (token) {
        await api.post('/v1/auth/password-reset/confirm', { token, newPassword: value })
      } else {
        await api.post('/v1/auth/password-reset', { email: value })
      }
      return true
    })
    if (ok) setDone(true)
  }

  if (done) {
    return (
      <AuthLayout
        title={token ? 'Password changed' : 'Check your email'}
        outcome={token ? 'success' : 'mail'}
        hint={
          <span role="status" data-testid="reset-done">
            {token
              ? 'Your password is changed. You can sign in with it now.'
              : 'If that address has an account, a link is on its way. It works for one hour. Check your spam folder too.'}
          </span>
        }
      >
        <Button
          component={Link}
          to="/login"
          variant={token ? 'contained' : 'outlined'}
          size="large"
          fullWidth
        >
          Sign in
        </Button>
      </AuthLayout>
    )
  }
  return (
    <AuthLayout
      title={token ? 'Choose a new password' : 'Reset your password'}
      hint={token ? undefined : 'We send a link to the address you signed up with.'}
      other={<Link to="/login">Back to sign in</Link>}
    >
      <form onSubmit={(e) => void submit(e)} data-testid="reset-form">
        {token ? (
          <PasswordField
            label="New password"
            testId="reset-password"
            autoComplete="new-password"
            value={value}
            onChange={setValue}
          />
        ) : (
          <Field
            label="Email"
            testId="reset-email"
            type="email"
            autoComplete="email"
            value={value}
            onChange={(e) => setValue(e.target.value)}
          />
        )}
        <ErrorLine message={error} />
        <Button
          size="large"
          fullWidth
          sx={{ mt: 5 }}
          type="submit"
          variant="contained"
          data-testid="reset-submit"
          disabled={busy || value === ''}
        >
          {token ? 'Change password' : 'Send the link'}
        </Button>
      </form>
    </AuthLayout>
  )
}
