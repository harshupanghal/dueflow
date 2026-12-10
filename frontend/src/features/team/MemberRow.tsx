import Button from '@mui/material/Button'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import { Field } from '../../components/Field'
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
      sx={{ gap: 3, px: 0, flexWrap: 'wrap' }}
    >
      <ListItemText primary={member.email} />
      <Field
        select
        label={`Role of ${member.email}`}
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
