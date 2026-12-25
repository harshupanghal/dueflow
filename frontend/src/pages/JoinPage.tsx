import Button from '@mui/material/Button'
import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, errorText } from '../api/client'
import { useSession } from '../api/session'
import type { InvitePreview } from '../api/types'
import { useAction } from '../api/useAction'
import { AuthLayout } from '../components/AuthLayout'
import { JoinForm } from '../components/JoinForm'
import { roleName } from '../components/roles'
import { useGoogle } from '../components/useGoogle'

const NO_TOKEN =
  'This link has no invitation token. Open the link in your invitation again, or ask for a new one.'

/** The invitation link lands here. It adds the workspace to the address's account; only an address
 *  without an account chooses a password or goes on with Google. */
export default function JoinPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const { me, loading, enter } = useSession()
  const navigate = useNavigate()
  const google = useGoogle()
  const { busy, error, run } = useAction()
  const [invite, setInvite] = useState<InvitePreview | null>(null)
  const [refusal, setRefusal] = useState(token ? null : NO_TOKEN)
  const [joined, setJoined] = useState(false)

  useEffect(() => {
    if (!token) return
    let live = true
    api
      .post<InvitePreview>('/v1/invites/preview', { token })
      .then((found) => live && setInvite(found))
      .catch((e) => live && setRefusal(errorText(e)))
    return () => {
      live = false
    }
  }, [token])

  async function join(password?: string) {
    if (!invite) return
    if (me?.email === invite.email) {
      if (await run(() => enter('join', { inviteId: invite.inviteId }))) navigate('/cases')
    } else if (await run(() => api.post('/v1/invites/accept', { token, password }))) {
      setJoined(true)
    }
  }

  if (refusal) {
    return (
      <AuthLayout
        title="This link does not work"
        outcome="danger"
        hint={<span role="alert">{refusal}</span>}
      >
        <Button onClick={() => navigate('/login')} variant="outlined" size="large" fullWidth>
          Go to sign in
        </Button>
      </AuthLayout>
    )
  }
  if (!invite || loading)
    return <AuthLayout title="One moment" hint={<span role="status">Opening…</span>} />
  if (joined) {
    return (
      <AuthLayout
        title="You are in"
        outcome="success"
        hint={
          <span role="status" data-testid="join-done">
            {invite.workspaceName} is added to {invite.email}.
          </span>
        }
      >
        <Button onClick={() => navigate('/login')} variant="contained" size="large" fullWidth>
          Sign in
        </Button>
      </AuthLayout>
    )
  }
  return (
    <AuthLayout
      title={`Join ${invite.workspaceName}`}
      hint={
        `${invite.email} is invited as ${roleName(invite.role)}.` +
        (me && me.email !== invite.email ? ` You are signed in as ${me.email}.` : '')
      }
    >
      <JoinForm
        invite={invite}
        busy={busy || google.busy}
        error={error ?? google.error}
        onJoin={(password) => void join(password)}
        onGoogle={(idToken) => void google.send(idToken, { inviteId: invite.inviteId })}
      />
    </AuthLayout>
  )
}
