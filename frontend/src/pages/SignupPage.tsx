import Button from '@mui/material/Button'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useAction } from '../api/useAction'
import { ErrorLine, Field } from '../components/Field'

export default function SignupPage() {
  const { busy, error, run } = useAction()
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

  if (sent) {
    return (
      <p role="status" data-testid="signup-sent">
        Check your email for a verification link, then <Link to="/login">sign in</Link>.
      </p>
    )
  }

  return (
    <form onSubmit={(e) => void submit(e)} data-testid="signup-form">
      <h1>Create your workspace</h1>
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
      <Field
        label="Password"
        testId="signup-password"
        type="password"
        autoComplete="new-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <ErrorLine message={error} />
      <Button type="submit" variant="contained" data-testid="signup-submit" disabled={busy}>
        {busy ? 'Creating…' : 'Create workspace'}
      </Button>
      <p>
        Already have an account? <Link to="/login">Sign in</Link>
      </p>
    </form>
  )
}
