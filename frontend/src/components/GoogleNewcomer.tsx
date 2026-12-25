import Button from '@mui/material/Button'
import Divider from '@mui/material/Divider'
import { AuthLayout } from './AuthLayout'
import { roleName } from './roles'
import type { useGoogle } from './useGoogle'
import { WorkspaceName } from './WorkspaceName'
import { WorkspaceRow } from './WorkspaceRow'

/** After Google, for an address DueFlow does not know: join the workspace that invited it, or name
 *  a new one. Nothing exists until the person does one of the two. */
export function GoogleNewcomer({
  google,
  name,
}: {
  google: ReturnType<typeof useGoogle>
  name?: string
}) {
  const { newAddress, busy, error, send, startOver } = google
  if (!newAddress) return null
  const { idToken, email, invitations } = newAddress
  const invited = invitations.length > 0
  return (
    <AuthLayout
      title={invited ? 'You are invited' : 'Name your workspace'}
      hint={
        invited
          ? `${email} has an invitation waiting.`
          : `Google confirmed ${email}. Your workspace holds your company’s papers, and you will be its Owner.`
      }
      other={
        <Button onClick={startOver} sx={{ ml: -4 }}>
          Use another account
        </Button>
      }
    >
      {invitations.map((i) => (
        <WorkspaceRow
          key={i.inviteId}
          name={i.workspaceName}
          detail={roleName(i.role)}
          action="Join"
          busy={busy}
          testId="invitation"
          onChoose={() => void send(idToken, { inviteId: i.inviteId })}
        />
      ))}
      {invited && (
        <Divider sx={{ my: 5, color: 'text.secondary', fontSize: '0.875rem' }}>
          or start your own
        </Divider>
      )}
      <WorkspaceName
        busy={busy}
        error={error}
        initial={name}
        onName={(workspaceName) => void send(idToken, { workspaceName })}
      />
    </AuthLayout>
  )
}
