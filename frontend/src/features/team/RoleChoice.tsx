import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { ROLE_NAMES } from '../../components/roles'

const ROLE_HINTS: Record<string, string> = {
  'accounts-executive': 'Prepares cases, checks them and drafts messages.',
  owner: 'Also approves messages and manages the team.',
}

export function RoleChoice({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <Box component="fieldset" sx={{ border: 0, p: 0, m: 0, display: 'grid', gap: 2 }}>
      <Typography component="legend" variant="subtitle2" sx={{ p: 0, mb: 2 }}>
        Role
      </Typography>
      {Object.keys(ROLE_HINTS).map((role) => (
        <Box
          component="label"
          key={role}
          sx={{
            display: 'flex',
            gap: 3,
            alignItems: 'flex-start',
            p: 4,
            cursor: 'pointer',
            borderRadius: 2,
            border: 1,
            borderColor: value === role ? 'primary.main' : 'divider',
            bgcolor: value === role ? 'background.default' : 'background.paper',
          }}
        >
          <Box
            component="input"
            type="radio"
            name="invite-role"
            value={role}
            data-testid={`invite-role-${role}`}
            checked={value === role}
            onChange={() => onChange(role)}
            sx={{ mt: 1, accentColor: 'primary.main' }}
          />
          <span>
            <Typography variant="subtitle2" component="span" sx={{ display: 'block' }}>
              {ROLE_NAMES[role]}
            </Typography>
            <Typography variant="body2" component="span" color="textSecondary">
              {ROLE_HINTS[role]}
            </Typography>
          </span>
        </Box>
      ))}
    </Box>
  )
}
