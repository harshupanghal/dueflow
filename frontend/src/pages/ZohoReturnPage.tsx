import Button from '@mui/material/Button'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api, errorText } from '../api/client'
import { ErrorLine } from '../components/Field'
import { PageHeader } from '../components/PageHeader'

const ACCOUNTS = '/settings?part=accounts'
// The code works once, and StrictMode runs effects twice: both runs share one request.
const requests = new Map<string, Promise<unknown>>()

function connectOnce(code: string, state: string, location: string) {
  let request = requests.get(code)
  if (!request) {
    request = api.post('/v1/connections/zoho', { code, state, location })
    requests.set(code, request)
  }
  return request
}

/** Where Zoho sends a person back to after they agreed, or did not. */
export default function ZohoReturnPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const code = params.get('code')
  const state = params.get('state')
  const location = params.get('location') ?? 'in'
  const [error, setError] = useState(code && state ? null : 'Zoho Books was not connected.')

  useEffect(() => {
    if (!code || !state) return
    let live = true
    connectOnce(code, state, location)
      .then(() => live && navigate(ACCOUNTS, { replace: true }))
      .catch((e) => live && setError(errorText(e)))
    return () => {
      live = false
    }
  }, [code, state, location, navigate])

  return (
    <>
      <PageHeader
        title="Connect Zoho Books"
        description={error ? 'Nothing was connected.' : 'One moment, finishing the sign-in…'}
      />
      <ErrorLine message={error} />
      {error && (
        <Button component={Link} to={ACCOUNTS} variant="outlined" sx={{ mt: 4 }}>
          Back to Settings
        </Button>
      )}
    </>
  )
}
