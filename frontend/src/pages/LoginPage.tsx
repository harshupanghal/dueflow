import Button from '@mui/material/Button'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useSession } from '../api/session'
import { useAction } from '../api/useAction'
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
    <form onSubmit={(e) => void submit(e)} data-testid="login-form">
      <h1>Sign in</h1>
      <Field
        label="Email"
        testId="login-email"
        type="email"
        autoComplete="email"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />
      <Field
        label="Password"
        testId="login-password"
        type="password"
        autoComplete="current-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <ErrorLine message={error} />
      <Button type="submit" variant="contained" data-testid="login-submit" disabled={busy}>
        {busy ? 'Signing in…' : 'Sign in'}
      </Button>
      <p>
        No account? <Link to="/signup">Sign up</Link>
      </p>
    </form>
  )
}
