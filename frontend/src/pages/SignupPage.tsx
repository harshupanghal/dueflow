import Typography from '@mui/material/Typography'
import Button from '@mui/material/Button'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { useSession } from '../api/session'
import { useAction } from '../api/useAction'
import { PasswordField } from '../components/PasswordField'
import { AuthLayout } from '../components/AuthLayout'
import { ErrorLine, Field } from '../components/Field'
import { GoogleSignIn } from '../components/GoogleSignIn'
import { ResendVerification } from '../components/ResendVerification'

export default function SignupPage() {
  const { busy, error, run } = useAction()
  const { signInWithGoogle } = useSession()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [workspaceName, setWorkspaceName] = useState('')
  const [sent, setSent] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    const done = await run(async () => {
      await api.post('/v1/auth/signup', { email, password, workspaceName })
      return true
    })
    if (done) setSent(true)
  }

  // Google has verified the address, so the workspace opens at once; no email to wait for.
  async function google(idToken: string) {
    const done = await run(async () => {
      await signInWithGoogle({ idToken, workspaceName })
      return true
    })
    if (done) navigate('/cases')
  }

  if (sent) {
    return (
      <AuthLayout
        title="Check your email"
        outcome="mail"
        hint={
          <span role="status" data-testid="signup-sent">
            We sent a verification link to {email}. Open it, then <Link to="/login">sign in</Link>.
          </span>
        }
      >
        <Typography>Nothing arrived after a few minutes?</Typography>
        <ResendVerification email={email} />
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      title="Create your workspace"
      hint="You will be its Owner. You can invite your team afterwards."
      other={
        <>
          Already have an account? <Link to="/login">Sign in</Link>
        </>
      }
    >
      <form onSubmit={(e) => void submit(e)} data-testid="signup-form">
        <Field
          label="Workspace name"
          placeholder="Your company’s name"
          autoComplete="organization"
          testId="signup-workspace"
          value={workspaceName}
          onChange={(e) => setWorkspaceName(e.target.value)}
        />
        <GoogleSignIn onToken={(t) => void google(t)} />
        <Field
          label="Email"
          testId="signup-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <PasswordField
          label="Password"
          testId="signup-password"
          autoComplete="new-password"
          value={password}
          onChange={setPassword}
        />
        <ErrorLine message={error} />
        <Button
          type="submit"
          variant="contained"
          data-testid="signup-submit"
          size="large"
          fullWidth
          sx={{ mt: 5 }}
          disabled={busy}
        >
          {busy ? 'Creating…' : 'Create workspace'}
        </Button>
      </form>
    </AuthLayout>
  )
}
