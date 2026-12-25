import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { useSession } from '../../api/session'
import { useCan } from '../../api/useCan'
import { DeleteWorkspace } from './DeleteWorkspace'
import { NameForm } from './NameForm'
import { SettingsSection } from './SettingsSection'

export function WorkspacePanel() {
  const { me } = useSession()
  const [deleting, setDeleting] = useState(false)
  const mayManage = useCan(me?.allowedActions, 'manage-workspace')
  if (!me) return null
  const name = me.workspaceName ?? ''
  if (!mayManage)
    return (
      <SettingsSection title={name}>
        <Typography color="textSecondary">
          Only an Owner can rename or delete this workspace.
        </Typography>
      </SettingsSection>
    )
  return (
    <>
      <SettingsSection title="Name" hint="Everyone in the workspace sees it.">
        <NameForm
          label="Workspace name"
          testId="workspace-name"
          path="/v1/workspace"
          current={name}
          autoComplete="organization"
        />
      </SettingsSection>
      <SettingsSection
        title="Delete this workspace"
        hint="It closes for everyone at once. You can restore it for 7 days, then everything in it is erased for good."
      >
        <Button
          color="error"
          variant="outlined"
          data-testid="workspace-delete"
          onClick={() => setDeleting(true)}
        >
          Delete workspace
        </Button>
      </SettingsSection>
      {deleting && <DeleteWorkspace name={name} onClose={() => setDeleting(false)} />}
    </>
  )
}
