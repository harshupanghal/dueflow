import Button from '@mui/material/Button'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { firstPage } from '../api/firstPage'
import { useSession } from '../api/session'
import { useAction } from '../api/useAction'
import { PasswordField } from '../components/PasswordField'
import { AuthLayout } from '../components/AuthLayout'
import { ErrorLine, Field } from '../components/Field'
import { GoogleNewcomer } from '../components/GoogleNewcomer'
import { useGoogle } from '../components/useGoogle'
import { GoogleSignIn } from '../components/GoogleSignIn'
import { ResendVerification } from '../components/ResendVerification'

const NOT_VERIFIED = 'Verify your email address to sign in.'

export default function LoginPage() {
  const { signIn } = useSession()
  const google = useGoogle()
  const navigate = useNavigate()
  const { busy, error, run } = useAction()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    const me = await run(() => signIn({ email, password }))
    if (me) navigate(firstPage(me))
  }

  if (google.newAddress) return <GoogleNewcomer google={google} />
  return (
    <AuthLayout
      title="Welcome back"
      hint="See what is waiting and pick up where you left it."
      other={
        <>
          New to DueFlow? <Link to="/signup">Create your workspace</Link>
        </>
      }
    >
      <form onSubmit={(e) => void submit(e)} data-testid="login-form">
        <GoogleSignIn onToken={(t) => void google.send(t)} />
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
          aside={<Link to="/reset">Forgot your password?</Link>}
        />
        <ErrorLine message={error ?? google.error} />
        {error === NOT_VERIFIED && <ResendVerification email={email} />}
        <Button
          type="submit"
          variant="contained"
          data-testid="login-submit"
          size="large"
          fullWidth
          sx={{ mt: 5 }}
          disabled={busy || google.busy}
        >
          {busy ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>
    </AuthLayout>
  )
}
