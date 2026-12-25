import Button from '@mui/material/Button'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, errorText } from '../api/client'
import { AuthLayout } from '../components/AuthLayout'

// The token works once, and StrictMode runs effects twice: both runs share one request.
const requests = new Map<string, Promise<void>>()

function verifyOnce(token: string) {
  let request = requests.get(token)
  if (!request) {
    request = api.post<void>('/v1/auth/verify-email', { token })
    requests.set(token, request)
  }
  return request
}

export default function VerifyPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [state, setState] = useState<'working' | 'done' | 'failed'>(token ? 'working' : 'failed')
  const [message, setMessage] = useState(token ? '' : 'This link has no verification token.')

  useEffect(() => {
    if (!token) return
    let live = true
    verifyOnce(token)
      .then(() => live && setState('done'))
      .catch((e) => {
        if (!live) return
        setState('failed')
        setMessage(errorText(e))
      })
    return () => {
      live = false
    }
  }, [token])

  if (state === 'working')
    return <AuthLayout title="One moment" hint={<span role="status">Verifying your email…</span>} />
  if (state === 'done') {
    return (
      <AuthLayout
        title="Your email is verified"
        outcome="success"
        hint={
          <span role="status" data-testid="verify-done">
            Your workspace is ready.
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
    <AuthLayout
      title="This link did not work"
      outcome="danger"
      hint={
        <span role="alert" data-testid="verify-failed">
          {message}
        </span>
      }
    >
      <Button component={Link} to="/signup" variant="outlined" size="large" fullWidth>
        Start again
      </Button>
    </AuthLayout>
  )
}
