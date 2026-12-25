import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import Divider from '@mui/material/Divider'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useSession } from '../api/session'
import { useAction } from '../api/useAction'
import { ErrorLine } from './Field'
import { Icon } from './Icon'
import { roleName } from './roles'

/** The workspace being worked in and the person's role there; the menu goes to another one. */
export function WorkspaceMenu({ onChosen }: { onChosen?: () => void }) {
  const { me, enter } = useSession()
  const navigate = useNavigate()
  const { busy, error, run } = useAction()
  const [anchor, setAnchor] = useState<HTMLElement | null>(null)
  if (!me?.workspaceName) return null
  const { workspaces = [], invitations = [] } = me

  async function go(...where: Parameters<typeof enter>) {
    setAnchor(null)
    if (!(await run(() => enter(...where)))) return
    navigate('/cases')
    onChosen?.()
  }

  function create() {
    setAnchor(null)
    navigate('/workspaces?new=1')
    onChosen?.()
  }

  return (
    <>
      <ButtonBase
        onClick={(e) => setAnchor(e.currentTarget)}
        disabled={busy}
        aria-haspopup="menu"
        aria-expanded={anchor !== null}
        data-testid="workspace-menu"
        sx={{
          width: '100%',
          gap: 2,
          px: 3,
          py: 2,
          borderRadius: 2,
          textAlign: 'left',
          fontFamily: 'inherit',
          '&:hover': { bgcolor: 'action.hover' },
        }}
      >
        <Box component="span" sx={{ flexGrow: 1, minWidth: 0 }}>
          <Typography component="span" noWrap sx={{ display: 'block', fontWeight: 600 }}>
            {me.workspaceName}
          </Typography>
          <Typography component="span" variant="caption" color="textSecondary">
            {roleName(me.role)}
            {invitations.length > 0 && ' · invitation waiting'}
          </Typography>
        </Box>
        <Icon name="sort" sx={{ fontSize: 18, color: 'text.secondary' }} />
      </ButtonBase>
      <ErrorLine message={error} />
      <Menu
        anchorEl={anchor}
        open={anchor !== null}
        onClose={() => setAnchor(null)}
        slotProps={{ paper: { sx: { width: 280 } } }}
      >
        {workspaces
          .filter((w) => !w.erasedAt)
          .map((w) => {
            const here = w.workspaceId === me.workspaceId
            return (
              <MenuItem
                key={w.workspaceId}
                selected={here}
                onClick={() =>
                  here ? setAnchor(null) : void go('switch', { workspaceId: w.workspaceId })
                }
              >
                <ListItemText
                  primary={w.name}
                  secondary={roleName(w.role)}
                  slotProps={{ primary: { noWrap: true } }}
                />
                {here && <Icon name="check" weight="bold" sx={{ fontSize: 18 }} />}
              </MenuItem>
            )
          })}
        {invitations.map((i) => (
          <MenuItem key={i.inviteId} onClick={() => void go('join', { inviteId: i.inviteId })}>
            <ListItemText
              primary={i.workspaceName}
              secondary={`Invited as ${roleName(i.role)}`}
              slotProps={{ primary: { noWrap: true } }}
            />
            <Typography sx={{ color: 'primary.main', fontWeight: 600 }}>Join</Typography>
          </MenuItem>
        ))}
        <Divider />
        <MenuItem onClick={create}>
          <ListItemIcon>
            <Icon name="plus" sx={{ fontSize: 18 }} />
          </ListItemIcon>
          Create another workspace
        </MenuItem>
      </Menu>
    </>
  )
}
