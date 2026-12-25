import Button from '@mui/material/Button'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import { Initials } from '../../components/Initials'
import { QuietSelect } from '../../components/QuietSelect'
import { ROLE_NAMES } from '../../components/roles'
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
      <QuietSelect
        label={`Role of ${member.email}`}
        testId={`role-${member.email}`}
        value={member.role}
        disabled={busy}
        onChange={onRole}
        options={Object.entries(ROLE_NAMES).map(([value, label]) => ({ value, label }))}
      />
      <Button color="error" disabled={busy} onClick={onRemove}>
        Remove
      </Button>
    </ListItem>
  )
}
