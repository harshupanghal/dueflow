import Button from '@mui/material/Button'
import Divider from '@mui/material/Divider'
import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useSession } from '../api/session'
import { useAction } from '../api/useAction'
import { AuthLayout } from '../components/AuthLayout'
import { ErrorLine } from '../components/Field'
import { Icon } from '../components/Icon'
import { day } from '../components/day'
import { roleName } from '../components/roles'
import { WorkspaceName } from '../components/WorkspaceName'
import { WorkspaceRow } from '../components/WorkspaceRow'

/** Which workspace to work in: the ones this address belongs to, the ones it is invited to, or a
 *  new one. The one used last comes first. */
export default function WorkspacesPage() {
  const { me, enter, signOut } = useSession()
  const [params] = useSearchParams()
  const [naming, setNaming] = useState(params.has('new'))
  const { busy, error, run } = useAction()
  const navigate = useNavigate()
  if (!me) return null
  const { workspaces = [], invitations = [] } = me
  const open = workspaces.filter((w) => !w.erasedAt)
  const closed = workspaces.filter((w) => w.erasedAt)

  async function go(...where: Parameters<typeof enter>) {
    if (await run(() => enter(...where))) navigate('/cases')
  }

  return (
    <AuthLayout
      title="Choose a workspace"
      hint={`Signed in as ${me.email}.`}
      other={
        <Button onClick={() => void signOut()} sx={{ ml: -4 }}>
          Sign out
        </Button>
      }
    >
      {!naming && <ErrorLine message={error} />}
      {open.map((w) => (
        <WorkspaceRow
          key={w.workspaceId}
          name={w.name}
          detail={roleName(w.role)}
          busy={busy}
          testId="workspace"
          onChoose={() =>
            w.workspaceId === me.workspaceId
              ? navigate('/cases')
              : void go('switch', { workspaceId: w.workspaceId })
          }
        />
      ))}
      {invitations.map((i) => (
        <WorkspaceRow
          key={i.inviteId}
          name={i.workspaceName}
          detail={`Invited as ${roleName(i.role)}`}
          action="Join"
          busy={busy}
          testId="invitation"
          onChoose={() => void go('join', { inviteId: i.inviteId })}
        />
      ))}
      {closed.map((w) => (
        <WorkspaceRow
          key={w.workspaceId}
          name={w.name}
          detail={`Deleted. Erased for good on ${day(w.erasedAt!)}.`}
          action={w.mayRestore ? 'Restore' : undefined}
          busy={busy}
          testId="workspace-closed"
          onChoose={
            w.mayRestore ? () => void go('restore', { workspaceId: w.workspaceId }) : undefined
          }
        />
      ))}
      <Divider sx={{ my: 5 }} />
      {naming ? (
        <WorkspaceName busy={busy} error={error} onName={(name) => void go('create', { name })} />
      ) : (
        <Button
          startIcon={<Icon name="plus" />}
          onClick={() => setNaming(true)}
          data-testid="workspace-new"
        >
          Create another workspace
        </Button>
      )}
    </AuthLayout>
  )
}
