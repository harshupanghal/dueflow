import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import { useMemo, useState } from 'react'
import type { Buyer, CaseSummary } from '../../api/types'
import { useCaseList } from '../../api/useCaseList'
import { DataTable } from '../../components/DataTable'
import { EmptyState } from '../../components/EmptyState'
import { ErrorLine } from '../../components/Field'
import { QuietSelect } from '../../components/QuietSelect'
import { RowLink } from '../../components/RowLink'
import { SearchField } from '../../components/SearchField'
import { StateChip, stateName } from '../../components/StateChip'
import { TableSkeleton } from '../../components/TableSkeleton'
import type { Column } from '../../components/useRows'

/** Every state a case can be in, with what a person does next there. */
const NEXT_STEPS: Record<string, string> = {
  new: 'Add the documents',
  'documents-ready': 'Read the values, or type them',
  'values-review': 'Confirm the values',
  'ready-for-checks': 'Run the checks',
  'checks-complete': 'Write to the buyer',
  'awaiting-approval': 'The Owner approves the message',
  sent: 'Wait for the buyer’s answer',
  accepted: 'Close the case',
  closed: 'Nothing',
}

export function CaseList({ buyers }: { buyers: Buyer[] }) {
  const [q, setQ] = useState('')
  const [state, setState] = useState('')
  const [buyerId, setBuyerId] = useState('')
  const filters = useMemo(() => ({ q, state, buyerId }), [q, state, buyerId])
  const { cases, error, hasMore, loadMore } = useCaseList(filters)
  const filtered = Boolean(q.trim() || state || buyerId)
  const columns: Column<CaseSummary>[] = [
    {
      id: 'case',
      header: 'Case',
      width: '26%',
      cell: (c) => (
        <RowLink
          to={`/cases/${c.caseId}`}
          detail={buyers.find((b) => b.buyerId === c.buyerId)?.name}
        >
          {c.caseNumber}
        </RowLink>
      ),
    },
    { id: 'state', header: 'State', width: '20%', cell: (c) => <StateChip state={c.state} /> },
    { id: 'next', header: 'Next step', width: '24%', cell: (c) => NEXT_STEPS[c.state] },
    { id: 'po', header: 'Purchase order', cell: (c) => c.poReference },
    { id: 'invoice', header: 'Invoice', cell: (c) => c.invoiceNumber || null },
  ]

  return (
    <section aria-label="Case list">
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 3, mb: 4 }}>
        <SearchField
          hint="Case, PO or invoice number"
          testId="case-search"
          value={q}
          onChange={setQ}
        />
        <QuietSelect
          label="State"
          testId="case-filter-state"
          value={state}
          onChange={setState}
          any="Any state"
          options={Object.keys(NEXT_STEPS).map((s) => ({ value: s, label: stateName(s) }))}
        />
        <QuietSelect
          label="Buyer"
          testId="case-filter-buyer"
          value={buyerId}
          onChange={setBuyerId}
          any="Any buyer"
          options={buyers.map((b) => ({ value: b.buyerId, label: b.name }))}
        />
      </Box>
      <ErrorLine message={error} />
      {cases === null && !error && <TableSkeleton />}
      {cases?.length === 0 && (
        <EmptyState
          icon="cases"
          testId="cases-empty"
          title={filtered ? 'No cases match.' : 'No cases yet.'}
          hint={
            filtered
              ? 'Try fewer words, or another state or buyer.'
              : 'Add a buyer, then create your first case.'
          }
        />
      )}
      {cases !== null && cases.length > 0 && (
        <DataTable
          label="Cases"
          rows={cases}
          columns={columns}
          rowKey={(c) => c.caseId}
          rowTestId={(c) => `case-item-${c.caseNumber}`}
        />
      )}
      {hasMore && (
        <Box sx={{ mt: 5, textAlign: 'center' }}>
          <Button variant="outlined" data-testid="cases-more" onClick={() => void loadMore()}>
            Load more
          </Button>
        </Box>
      )}
    </section>
  )
}
