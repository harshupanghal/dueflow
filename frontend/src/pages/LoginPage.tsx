import Typography from '@mui/material/Typography'
import Button from '@mui/material/Button'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useSession } from '../api/session'
import { useAction } from '../api/useAction'
import { PasswordField } from '../components/PasswordField'
import { AuthLayout } from '../components/AuthLayout'
import { ErrorLine, Field } from '../components/Field'

export default function LoginPage() {
  const { signIn } = useSession()
  const navigate = useNavigate()
  const { busy, error, run } = useAction()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    const done = await run(async () => {
      await signIn({ email, password })
      return true
    })
    if (done) navigate('/cases')
  }

  return (
    <AuthLayout>
      <form onSubmit={(e) => void submit(e)} data-testid="login-form">
        <Typography variant="h5" component="h1" gutterBottom>
          Sign in
        </Typography>
        <Typography color="text.secondary" sx={{ mb: 3 }}>
          Pick up your invoice cases where you left them.
        </Typography>
        <Field
          label="Email"
          testId="login-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <PasswordField
          label="Password"
          testId="login-password"
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
        />
        <ErrorLine message={error} />
        <Button
          type="submit"
          variant="contained"
          data-testid="login-submit"
          size="large"
          fullWidth
          sx={{ mt: 3, mb: 2 }}
          disabled={busy}
        >
          {busy ? 'Signing in…' : 'Sign in'}
        </Button>
        <p>
          <Link to="/reset">Forgot your password?</Link>
        </p>
        <p>
          No account? <Link to="/signup">Sign up</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
