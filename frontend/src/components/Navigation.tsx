import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { NavLink } from 'react-router-dom'
import { neutrals } from '../theme/tokens'
import { Icon } from './Icon'
import type { IconName } from './Icon'

export interface NavPage {
  path: string
  label: string
}

const ICONS: Record<string, IconName> = {
  Overview: 'overview',
  Approvals: 'approvals',
  Cases: 'cases',
  Orders: 'orders',
  Payments: 'payments',
  Stock: 'stock',
  Procurement: 'procurement',
  Records: 'records',
  Knowledge: 'knowledge',
  Team: 'team',
  Audit: 'audit',
  Settings: 'settings',
}

/** What each person starts from comes first and needs no name; the rest is grouped by the work. */
const GROUPS: { name?: string; labels: string[] }[] = [
  { labels: ['Overview', 'Approvals'] },
  { name: 'Selling', labels: ['Cases', 'Orders', 'Payments'] },
  { name: 'Making', labels: ['Stock', 'Procurement'] },
  { name: 'Company', labels: ['Records', 'Knowledge', 'Team', 'Audit', 'Settings'] },
]

const link = {
  justifyContent: 'flex-start',
  width: '100%',
  minHeight: 34,
  px: 3,
  color: 'text.secondary',
  '&:hover': { bgcolor: neutrals.subtle, color: 'text.primary' },
  '& .here, &.active .elsewhere': { display: 'none' },
  '&.active .here': { display: 'block' },
  '&.active': { bgcolor: neutrals.subtle, color: 'primary.main', fontWeight: 600 },
} as const

const NAV_ICON = { '&&': { fontSize: 20 } }

/** Filled for the page a person is on, outlined for the others. */
function PageIcon({ name }: { name: IconName }) {
  return (
    <>
      <Icon name={name} className="elsewhere" sx={NAV_ICON} />
      <Icon name={name} weight="fill" className="here" sx={NAV_ICON} />
    </>
  )
}

export function Navigation({ pages, onChosen }: { pages: NavPage[]; onChosen?: () => void }) {
  const known = GROUPS.flatMap((g) => g.labels)
  const rest = pages.filter((p) => !known.includes(p.label)).map((p) => p.label)
  const groups = rest.length > 0 ? [...GROUPS, { labels: rest }] : GROUPS
  return (
    <Box component="nav" aria-label="Main" sx={{ display: 'grid', gap: 5 }}>
      {groups.map((group) => {
        const shown = pages
          .filter((p) => group.labels.includes(p.label))
          .sort((a, b) => group.labels.indexOf(a.label) - group.labels.indexOf(b.label))
        if (shown.length === 0) return null
        return (
          <Box key={group.name ?? shown[0].label}>
            {group.name && (
              <Typography
                variant="caption"
                component="p"
                color="textSecondary"
                sx={{ px: 3, mb: 1 }}
              >
                {group.name}
              </Typography>
            )}
            {shown.map((p) => (
              <Button
                key={p.path}
                component={NavLink}
                to={p.path}
                onClick={onChosen}
                startIcon={ICONS[p.label] && <PageIcon name={ICONS[p.label]} />}
                data-testid={`nav-${p.label.toLowerCase()}`}
                sx={link}
              >
                {p.label}
              </Button>
            ))}
          </Box>
        )
      })}
    </Box>
  )
}
