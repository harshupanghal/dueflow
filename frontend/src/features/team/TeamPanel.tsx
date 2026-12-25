import Button from '@mui/material/Button'
import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import { useAction } from '../../api/useAction'
import { Initials } from '../../components/Initials'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorLine } from '../../components/Field'
import { TableSkeleton } from '../../components/TableSkeleton'
import { InviteForm } from './InviteForm'
import { MemberRow } from './MemberRow'
import { ROLE_NAMES } from '../../components/roles'
import type { Member, Team } from './types'

export function TeamPanel() {
  const [team, setTeam] = useState<Team | null>(null)
  const [refused, setRefused] = useState<string | null>(null)
  const [inviting, setInviting] = useState(false)
  const [removing, setRemoving] = useState<Member | null>(null)
  const { busy, error, run } = useAction()

  const load = useCallback(() => {
    api
      .get<Team>('/v1/users')
      .then(setTeam)
      .catch((e) => setRefused(errorText(e)))
  }, [])
  useEffect(load, [load])

  if (refused) return <ErrorLine message={refused} />
  if (!team) return <TableSkeleton />

  async function change(task: () => Promise<unknown>) {
    await run(task)
    load()
  }

  return (
    <>
      <SectionHeader
        id="members-title"
        underTab
        hint="Owners approve messages and manage the team."
        title="Members"
        action={
          <Button variant="contained" data-testid="invite-open" onClick={() => setInviting(true)}>
            Invite someone
          </Button>
        }
      />
      <ErrorLine message={error} />
      <List disablePadding>
        {team.users.map((member) => (
          <MemberRow
            key={member.userId}
            member={member}
            busy={busy}
            onRole={(role) => void change(() => api.patch(`/v1/users/${member.userId}`, { role }))}
            onRemove={() => setRemoving(member)}
          />
        ))}
      </List>
      {team.invites.length > 0 && (
        <section aria-label="Waiting invitations">
          <Typography variant="h6" component="h2" sx={{ mt: 12, mb: 3 }}>
            Waiting invitations
          </Typography>
          <List disablePadding>
            {team.invites.map((invite) => (
              <ListItem
                key={invite.inviteId}
                data-testid={`invite-${invite.email}`}
                sx={{ gap: 4, px: 0 }}
              >
                <Initials of={invite.email} />
                <ListItemText
                  primary={invite.email}
                  secondary={`${ROLE_NAMES[invite.role] ?? invite.role} · ${invite.status}`}
                />
                <Stack direction="row">
                  <Button
                    disabled={busy}
                    onClick={() =>
                      void change(() => api.post(`/v1/invites/${invite.inviteId}/resend`))
                    }
                  >
                    Resend
                  </Button>
                </Stack>
              </ListItem>
            ))}
          </List>
        </section>
      )}
      <SidePanel open={inviting} title="Invite someone" onClose={() => setInviting(false)}>
        <InviteForm onInvited={load} />
      </SidePanel>
      {removing && (
        <ConfirmDialog
          open
          title="Remove user"
          effect={`${removing.email} will be signed out and can no longer use this workspace.`}
          confirmLabel="Remove"
          onConfirm={async () => {
            await api.del(`/v1/users/${removing.userId}`)
            load()
          }}
          onClose={() => setRemoving(null)}
        />
      )}
    </>
  )
}
