import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import Drawer from '@mui/material/Drawer'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { useTheme } from '@mui/material/styles'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useSession } from '../api/session'
import { Brand } from './Brand'
import { Icon } from './Icon'
import { Initials } from './Initials'
import { Navigation } from './Navigation'
import type { NavPage } from './Navigation'
import { WorkspaceMenu } from './WorkspaceMenu'

const RAIL = 240

interface Props {
  pages: NavPage[]
  /** The page stands alone, as it does for someone signed out. */
  bare?: boolean
  children: ReactNode
}

/** Navigation beside the page on a wide screen, behind a menu button on a narrow one. */
export function AppShell({ pages, bare = false, children }: Props) {
  const { me } = useSession()
  const wide = useMediaQuery(useTheme().breakpoints.up('md'), { defaultMatches: true, noSsr: true })
  const [open, setOpen] = useState(false)
  if (!me || bare) return <Box component="main">{children}</Box>
  return (
    <Box sx={{ display: 'flex', flexDirection: { xs: 'column', md: 'row' }, minHeight: '100vh' }}>
      {wide ? (
        <Box
          component="header"
          sx={{
            bgcolor: 'background.default',
            width: RAIL,
            flexShrink: 0,
            position: 'sticky',
            top: 0,
            height: '100vh',
            borderRight: 1,
            borderColor: 'divider',
          }}
        >
          <Rail pages={pages} />
        </Box>
      ) : (
        <Box
          component="header"
          sx={{
            display: 'flex',
            alignItems: 'center',
            gap: 2,
            px: 2,
            py: 2,
            position: 'sticky',
            top: 0,
            zIndex: 'appBar',
            bgcolor: 'background.default',
          }}
        >
          <IconButton
            aria-label="Open the menu"
            aria-expanded={open}
            data-testid="menu-open"
            onClick={() => setOpen(true)}
          >
            <Icon name="menu" />
          </IconButton>
          <Brand onLight />
          <Drawer
            open={open}
            onClose={() => setOpen(false)}
            slotProps={{ paper: { sx: { width: 280, bgcolor: 'background.default' } } }}
          >
            <Rail pages={pages} onChosen={() => setOpen(false)} />
          </Drawer>
        </Box>
      )}
      <Box
        component="main"
        sx={{ flexGrow: 1, minWidth: 0, px: { xs: 4, sm: 6, lg: 11 }, py: { xs: 6, md: 9 } }}
      >
        <Box sx={{ maxWidth: 1320, mx: 'auto' }}>{children}</Box>
      </Box>
    </Box>
  )
}

function Rail({ pages, onChosen }: { pages: NavPage[]; onChosen?: () => void }) {
  const { me, signOut } = useSession()
  if (!me) return null
  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        gap: 6,
        height: '100%',
        px: 3,
        py: 5,
        overflowY: 'auto',
      }}
    >
      <Box sx={{ px: 3 }}>
        <Brand onLight />
      </Box>
      <WorkspaceMenu onChosen={onChosen} />
      <Navigation pages={pages} onChosen={onChosen} />
      <Box sx={{ mt: 'auto', pl: 2, display: 'flex', alignItems: 'center', gap: 2.5 }}>
        <ButtonBase
          component={Link}
          to="/settings"
          onClick={onChosen}
          aria-label="Your profile"
          title={me.email}
          sx={{ flexGrow: 1, minWidth: 0, gap: 2.5, justifyContent: 'flex-start', borderRadius: 2 }}
        >
          <Initials of={me.name ?? me.email} />
          <Typography variant="body2" component="span" noWrap>
            {me.name ?? me.email}
          </Typography>
        </ButtonBase>
        <Tooltip title="Sign out">
          <IconButton
            size="small"
            aria-label="Sign out"
            data-testid="sign-out"
            onClick={() => void signOut()}
          >
            <Icon name="leave" sx={{ fontSize: 20 }} />
          </IconButton>
        </Tooltip>
      </Box>
    </Box>
  )
}
