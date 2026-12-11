import Button from '@mui/material/Button'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import { Field } from '../../components/Field'
import { Initials } from '../../components/Initials'
import { ROLE_NAMES } from './types'
import type { Member } from './types'

interface Props {
  member: Member
  busy: boolean
  onRole: (role: string) => void
  onRemove: () => void
}

export function MemberRow({ member, busy, onRole, onRemove }: Props) {
  return (
    <ListItem
      data-testid={`member-${member.email}`}
      divider
      sx={{ gap: 4, px: 0, py: 3, flexWrap: 'wrap' }}
    >
      <Initials of={member.email} />
      <ListItemText primary={member.email} />
      <Field
        select
        label="Role"
        slotProps={{
          // the accessible name still says whose role this is
          htmlInput: {
            'data-testid': `role-${member.email}`,
            'aria-label': `Role of ${member.email}`,
          },
          select: { native: true },
          inputLabel: { shrink: true },
        }}
        testId={`role-${member.email}`}
        value={member.role}
        disabled={busy}
        sx={{ width: 240 }}
        onChange={(e) => onRole(e.target.value)}
      >
        {Object.entries(ROLE_NAMES).map(([value, name]) => (
          <option key={value} value={value}>
            {name}
          </option>
        ))}
      </Field>
      <Button color="error" disabled={busy} onClick={onRemove}>
        Remove
      </Button>
    </ListItem>
  )
}
