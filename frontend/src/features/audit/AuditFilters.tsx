import Stack from '@mui/material/Stack'
import { QuietSelect } from '../../components/QuietSelect'
import type { Narrowed } from './useAuditLog'
import { AREAS } from './words'
import type { AuditPageBody } from './words'

interface Props {
  narrowed: Narrowed
  people: AuditPageBody['people']
  onNarrow: (narrowed: Narrowed) => void
}

export function AuditFilters({ narrowed, people, onNarrow }: Props) {
  return (
    <Stack direction="row" spacing={3} useFlexGap sx={{ flexWrap: 'wrap', mb: 4 }}>
      <QuietSelect
        label="Part of the business"
        testId="audit-area"
        any="Everything"
        value={narrowed.area}
        onChange={(area) => onNarrow({ ...narrowed, area })}
        options={Object.entries(AREAS).map(([value, label]) => ({ value, label }))}
      />
      <QuietSelect
        label="Person"
        testId="audit-person"
        any="Everyone"
        value={narrowed.actorId}
        onChange={(actorId) => onNarrow({ ...narrowed, actorId })}
        options={people.map((p) => ({ value: p.userId, label: p.name }))}
      />
    </Stack>
  )
}
