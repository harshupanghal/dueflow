import Button from '@mui/material/Button'
import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import { useAction } from '../../api/useAction'
import { Columns } from '../../components/Columns'
import { Initials } from '../../components/Initials'
import { Panel } from '../../components/Panel'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorLine } from '../../components/Field'
import { InviteForm } from './InviteForm'
import { MemberRow } from './MemberRow'
import { ROLE_NAMES } from './types'
import type { Member, Team } from './types'

export function TeamPanel() {
  const [team, setTeam] = useState<Team | null>(null)
  const [refused, setRefused] = useState<string | null>(null)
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
  if (!team) return <p role="status">Loading the team…</p>

  async function change(task: () => Promise<unknown>) {
    await run(task)
    load()
  }

  return (
    <>
      <Columns
        main={
          <Panel>
            <Typography variant="h6" component="h2">
              Members
            </Typography>
            <ErrorLine message={error} />
            <List>
              {team.users.map((member) => (
                <MemberRow
                  key={member.userId}
                  member={member}
                  busy={busy}
                  onRole={(role) =>
                    void change(() => api.patch(`/v1/users/${member.userId}`, { role }))
                  }
                  onRemove={() => setRemoving(member)}
                />
              ))}
            </List>
            {team.invites.length > 0 && (
              <section aria-label="Waiting invitations">
                <Typography variant="h6" component="h2">
                  Waiting invitations
                </Typography>
                <List>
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
          </Panel>
        }
        side={
          <Panel>
            <Typography variant="h6" component="h2" sx={{ mb: 3 }}>
              Invite someone
            </Typography>
            <InviteForm onInvited={load} />
          </Panel>
        }
      />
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
