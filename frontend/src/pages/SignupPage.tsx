import Typography from '@mui/material/Typography'
import Button from '@mui/material/Button'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { CHOOSE } from '../api/firstPage'
import { useAction } from '../api/useAction'
import { PasswordField } from '../components/PasswordField'
import { AuthLayout } from '../components/AuthLayout'
import { ErrorLine, Field } from '../components/Field'
import { GoogleNewcomer } from '../components/GoogleNewcomer'
import { useGoogle } from '../components/useGoogle'
import { GoogleSignIn } from '../components/GoogleSignIn'
import { ResendVerification } from '../components/ResendVerification'

export default function SignupPage() {
  const { busy, error, run } = useAction()
  // Someone who came to create a workspace and has an account already can still add one.
  const google = useGoogle(() => `${CHOOSE}?new=1`)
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

  if (google.newAddress) return <GoogleNewcomer google={google} name={workspaceName} />
  if (sent) {
    return (
      <AuthLayout
        title="Check your email"
        outcome="mail"
        hint={
          <span role="status" data-testid="signup-sent">
            We are sending a link to <strong>{email}</strong>. It can take a few minutes, so check
            your spam folder too.
            <br />
            Open the link, then you can <Link to="/login">sign in</Link>.
          </span>
        }
      >
        <Typography>
          Nothing arrived after a few minutes? Check the address above, or ask for a new link.
        </Typography>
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
        <GoogleSignIn onToken={(t) => void google.send(t)} />
        <Field
          label="Workspace name"
          placeholder="Your company’s name"
          autoComplete="organization"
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
        <ErrorLine message={error ?? google.error} />
        <Button
          type="submit"
          variant="contained"
          data-testid="signup-submit"
          size="large"
          fullWidth
          sx={{ mt: 5 }}
          disabled={busy || google.busy}
        >
          {busy ? 'Creating…' : 'Create workspace'}
        </Button>
      </form>
    </AuthLayout>
  )
}
