import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Icon } from '../../components/Icon'
import type { IconName } from '../../components/Icon'

const SHOWN = 5

interface Props {
  title: string
  icon: IconName
  page: string
  children: ReactNode[]
}

/** One page's items: the first few, and a way to the rest. Nothing waiting shows nothing. */
export function InboxGroup({ title, icon, page, children }: Props) {
  if (children.length === 0) return null
  return (
    <Box component="section" aria-label={title} sx={{ minWidth: 0 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, pb: 2 }}>
        <Icon name={icon} sx={{ fontSize: 20, color: 'text.secondary' }} />
        <Typography variant="subtitle1" component="h2">
          {title}
        </Typography>
        <Typography variant="body2" sx={{ ml: 'auto' }}>
          <Link to={page}>{children.length > SHOWN ? `All ${children.length}` : 'Open'}</Link>
        </Typography>
      </Box>
      <Box
        component="ul"
        sx={{ m: 0, p: 0, listStyle: 'none', borderTop: 1, borderColor: 'divider' }}
      >
        {children.slice(0, SHOWN)}
      </Box>
    </Box>
  )
}

interface EntryProps {
  to: string
  name: string
  who?: string | null
  /** How many further reasons its own page gives. */
  more?: number
  children: ReactNode
}

export function Entry({ to, name, who, more = 0, children }: EntryProps) {
  return (
    <Box
      component="li"
      data-testid="inbox-entry"
      sx={{
        position: 'relative',
        display: 'flex',
        alignItems: 'center',
        gap: 3,
        px: 3,
        mx: -3,
        py: 2.5,
        borderBottom: 1,
        borderColor: 'divider',
        overflowWrap: 'anywhere',
        '&:hover': { bgcolor: 'background.default' },
      }}
    >
      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
        <Typography variant="body2">
          <Box
            component={Link}
            to={to}
            sx={{
              color: 'text.primary',
              fontWeight: 500,
              textDecoration: 'none',
              '&::after': { content: '""', position: 'absolute', inset: 0 },
              '&:hover': { color: 'primary.main' },
            }}
          >
            {name}
          </Box>
          {who && (
            <Box component="span" sx={{ color: 'text.secondary' }}>
              {' '}
              {who}
            </Box>
          )}
        </Typography>
        <Typography variant="body2" component="div">
          {children}
        </Typography>
      </Box>
      {more > 0 && (
        <Typography variant="caption" color="textSecondary" sx={{ whiteSpace: 'nowrap' }}>
          and {more} more
        </Typography>
      )}
      <Icon name="next" sx={{ fontSize: 16, color: 'text.secondary' }} />
    </Box>
  )
}
