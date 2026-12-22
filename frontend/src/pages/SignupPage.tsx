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
      <AuthLayout>
        <p role="status" data-testid="signup-sent">
          Check your email for a verification link, then <Link to="/login">sign in</Link>.
        </p>
        <p>Nothing arrived after a few minutes?</p>
        <ResendVerification email={email} />
      </AuthLayout>
    )
  }

  return (
    <AuthLayout>
      <form onSubmit={(e) => void submit(e)} data-testid="signup-form">
        <Typography variant="h5" component="h1" gutterBottom>
          Create your workspace
        </Typography>
        <Typography color="text.secondary" sx={{ mb: 3 }}>
          You will be its Owner. You can invite your team afterwards.
        </Typography>
        <Field
          label="Workspace name"
          testId="signup-workspace"
          value={workspaceName}
          onChange={(e) => setWorkspaceName(e.target.value)}
        />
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
          sx={{ mt: 3, mb: 2 }}
          disabled={busy}
        >
          {busy ? 'Creating…' : 'Create workspace'}
        </Button>
        <GoogleSignIn onToken={(t) => void google(t)} />
        <p>
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
