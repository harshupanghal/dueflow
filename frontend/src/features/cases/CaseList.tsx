import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Buyer } from '../../api/types'
import { useCaseList } from '../../api/useCaseList'
import { EmptyState } from '../../components/EmptyState'
import { ErrorLine, Field } from '../../components/Field'
import { Icon } from '../../components/Icon'
import { StateChip } from '../../components/StateChip'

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
      <Stack direction="row" spacing={3} useFlexGap sx={{ flexWrap: 'wrap' }}>
        <Field
          label="Search"
          placeholder="Case, PO or invoice number"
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
          label="Buyer"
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
        <Box sx={{ mt: 4 }}>
          <EmptyState
            icon="cases"
            testId="cases-empty"
            title={
              filtered
                ? 'No cases match.'
                : 'No cases yet. Add a buyer, then create your first case.'
            }
          />
        </Box>
      )}
      <List disablePadding sx={{ mt: 5 }}>
        {(cases ?? []).map((c) => (
          <ListItemButton
            key={c.caseId}
            component={Link}
            to={`/cases/${c.caseId}`}
            data-testid={`case-item-${c.caseNumber}`}
            divider
            sx={{ gap: 3, py: 4, px: 3, mx: -3, flexWrap: { xs: 'wrap', md: 'nowrap' } }}
          >
            <Box
              sx={{
                flexGrow: 1,
                minWidth: 0,
                display: 'grid',
                columnGap: 4,
                alignItems: 'center',
                gridTemplateColumns: {
                  xs: '1fr',
                  md: 'minmax(0, 0.6fr) minmax(0, 1.2fr) minmax(0, 1.6fr)',
                },
              }}
            >
              <Typography variant="subtitle1" component="span" noWrap>
                {c.caseNumber}
              </Typography>
              <Typography variant="body2" component="span" noWrap>
                {buyers.find((b) => b.buyerId === c.buyerId)?.name}
              </Typography>
              <Typography variant="body2" component="span" color="textSecondary" noWrap>
                PO {c.poReference}
                {c.invoiceNumber && ` · Invoice ${c.invoiceNumber}`}
              </Typography>
            </Box>
            <Box sx={{ width: { md: 170 }, flexShrink: 0 }}>
              <StateChip state={c.state} />
            </Box>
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
