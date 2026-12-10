import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemText from '@mui/material/ListItemText'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Buyer } from '../../api/types'
import { ErrorLine, Field } from '../../components/Field'
import { Icon } from '../../components/Icon'
import { StateChip } from '../../components/StateChip'
import { useCaseList } from './useCaseList'

const STATES = [
  'new',
  'documents-ready',
  'values-review',
  'ready-for-checks',
  'checks-complete',
  'awaiting-approval',
  'sent',
  'accepted',
  'closed',
]

export function CaseList({ buyers }: { buyers: Buyer[] }) {
  const [q, setQ] = useState('')
  const [state, setState] = useState('')
  const [buyerId, setBuyerId] = useState('')
  const filters = useMemo(() => ({ q, state, buyerId }), [q, state, buyerId])
  const { cases, error, hasMore, loadMore } = useCaseList(filters)
  const filtered = Boolean(q.trim() || state || buyerId)

  return (
    <section aria-label="Case list">
      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
        <Field
          label="Search case, PO or invoice number"
          testId="case-search"
          value={q}
          sx={{ flex: '2 1 240px' }}
          slotProps={{ htmlInput: { maxLength: 100, 'data-testid': 'case-search' } }}
          onChange={(e) => setQ(e.target.value)}
        />
        <Field
          select
          label="State"
          testId="case-filter-state"
          value={state}
          sx={{ flex: '1 1 150px' }}
          onChange={(e) => setState(e.target.value)}
        >
          <option value="">Any state</option>
          {STATES.map((s) => (
            <option key={s} value={s}>
              {s.replace(/-/g, ' ')}
            </option>
          ))}
        </Field>
        <Field
          select
          label="Filter by buyer"
          testId="case-filter-buyer"
          value={buyerId}
          sx={{ flex: '1 1 150px' }}
          onChange={(e) => setBuyerId(e.target.value)}
        >
          <option value="">Any buyer</option>
          {buyers.map((b) => (
            <option key={b.buyerId} value={b.buyerId}>
              {b.name}
            </option>
          ))}
        </Field>
      </Stack>
      <ErrorLine message={error} />
      {cases?.length === 0 && (
        <Box sx={{ textAlign: 'center', py: 12, px: 4 }}>
          <Icon name="cases" sx={{ fontSize: 40, color: 'text.secondary', mb: 2 }} />
          <Typography data-testid="cases-empty" color="text.secondary">
            {filtered
              ? 'No cases match.'
              : 'No cases yet. Add a buyer, then create your first case.'}
          </Typography>
        </Box>
      )}
      <List disablePadding sx={{ mt: 3 }}>
        {(cases ?? []).map((c) => (
          <ListItemButton
            key={c.caseId}
            component={Link}
            to={`/cases/${c.caseId}`}
            data-testid={`case-item-${c.caseNumber}`}
            divider
            sx={{ gap: 3, py: 3, px: 2, flexWrap: 'wrap' }}
          >
            <ListItemText
              primary={`${c.caseNumber} · PO ${c.poReference}`}
              secondary={[
                buyers.find((b) => b.buyerId === c.buyerId)?.name,
                c.invoiceNumber && `Invoice ${c.invoiceNumber}`,
              ]
                .filter(Boolean)
                .join(' · ')}
              slotProps={{ primary: { sx: { fontWeight: 600 } } }}
            />
            <StateChip state={c.state} />
            <Icon name="next" fontSize="small" sx={{ color: 'text.secondary' }} />
          </ListItemButton>
        ))}
      </List>
      {hasMore && (
        <Button data-testid="cases-more" onClick={() => void loadMore()}>
          Load more
        </Button>
      )}
    </section>
  )
}
