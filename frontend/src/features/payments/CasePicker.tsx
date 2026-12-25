import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemText from '@mui/material/ListItemText'
import { useMemo, useState } from 'react'
import { useCaseList } from '../../api/useCaseList'
import { Field } from '../../components/Field'

interface Props {
  onPick: (caseId: string, caseNumber: string) => void
  disabled?: boolean
}

/** Search cases by number, PO or invoice number and pick one (reused for assign and reassign). */
export function CasePicker({ onPick, disabled }: Props) {
  const [q, setQ] = useState('')
  const filters = useMemo(() => ({ q, state: '', buyerId: '' }), [q])
  const { cases } = useCaseList(filters)
  const matches = q.trim() ? (cases ?? []).slice(0, 5) : []

  return (
    <div>
      <Field
        label="Find a case"
        testId="case-picker-search"
        value={q}
        disabled={disabled}
        placeholder="Case, PO or invoice number"
        onChange={(e) => setQ(e.target.value)}
      />
      {matches.length > 0 && (
        <List dense data-testid="case-picker-results">
          {matches.map((c) => (
            <ListItemButton
              key={c.caseId}
              onClick={() => onPick(c.caseId, c.caseNumber)}
              disabled={disabled}
            >
              <ListItemText primary={c.caseNumber} secondary={c.invoiceNumber ?? c.poReference} />
            </ListItemButton>
          ))}
        </List>
      )}
    </div>
  )
}
