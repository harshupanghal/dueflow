import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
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
      <AuthLayout>
        <p role="status" data-testid="reset-done">
          {token
            ? 'Your password is changed. '
            : 'If that address has an account, we have sent a link. It works for one hour. '}
          <Link to="/login">Sign in</Link>
        </p>
      </AuthLayout>
    )
  }
  return (
    <AuthLayout>
      <form onSubmit={(e) => void submit(e)} data-testid="reset-form">
        <Typography variant="h5" component="h1" sx={{ mb: 3 }}>
          {token ? 'Choose a new password' : 'Reset your password'}
        </Typography>
        {token ? (
          <PasswordField
            label="New password (10 characters or more)"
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
          sx={{ mt: 3 }}
          type="submit"
          variant="contained"
          data-testid="reset-submit"
          disabled={busy || value === ''}
        >
          {token ? 'Change password' : 'Send the link'}
        </Button>
        <p>
          <Link to="/login">Back to sign in</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
