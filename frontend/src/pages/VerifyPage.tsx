import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, errorText } from '../api/client'

export default function VerifyPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [state, setState] = useState<'working' | 'done' | 'failed'>(token ? 'working' : 'failed')
  const [message, setMessage] = useState(token ? '' : 'This link has no verification token.')

  useEffect(() => {
    if (!token) return
    let live = true
    api
      .post<void>('/v1/auth/verify-email', { token })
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

  if (state === 'working') return <p role="status">Verifying your email…</p>
  if (state === 'done') {
    return (
      <p role="status" data-testid="verify-done">
        Your email is verified. <Link to="/login">Sign in</Link>.
      </p>
    )
  }
  return (
    <p role="alert" data-testid="verify-failed">
      {message} <Link to="/signup">Start again</Link>.
    </p>
  )
}
