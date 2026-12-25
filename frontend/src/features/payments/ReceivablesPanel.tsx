import Box from '@mui/material/Box'
import { useState } from 'react'
import { api } from '../../api/client'
import type { Receivables } from '../../api/types'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { PAYMENT_STATUS } from '../../components/PaymentStatusChip'
import type { PaymentStatus } from '../../components/PaymentStatusChip'
import { ViewFilter } from '../../components/ViewFilter'
import { ReceivablesSummary } from './ReceivablesSummary'
import { ReceivablesTable } from './ReceivablesTable'

const FILTERS: PaymentStatus[] = [
  'unpaid',
  'part-paid',
  'overpaid',
  'paid',
  'settled',
  'total-unknown',
]

/** What every case is owed and for how long, longest-owed first. Age is days since the invoice
 *  date (elapsed time, not a due date), shown only while money is still due. `refresh` changes
 *  after each statement upload: new credits change what is owed. */
export function ReceivablesPanel({ refresh = 0 }: { refresh?: number }) {
  const [status, setStatus] = useState<PaymentStatus | ''>('')
  const { state, data, error, reload } = useResource(
    () => api.get<Receivables>(`/v1/payments/receivables${status ? `?status=${status}` : ''}`),
    [status, refresh],
  )
  const content = data && (
    <>
      <ReceivablesSummary summary={data.summary} />
      <Box sx={{ mt: 9 }}>
        <ReceivablesTable
          items={data.items}
          filter={
            <ViewFilter
              label="Show cases by payment status"
              testId="receivables-filter"
              total={totalCount(data)}
              value={status}
              onChange={(id) => setStatus(id as PaymentStatus | '')}
              options={FILTERS.filter((s) => s === status || data.summary.counts[s]).map((s) => ({
                id: s,
                label: PAYMENT_STATUS[s].label,
                count: data.summary.counts[s] ?? 0,
              }))}
            />
          }
        />
      </Box>
      {data.items.length === 0 && (
        <EmptyState
          icon="file"
          testId="receivables-empty"
          title={status ? 'No case has this payment status.' : 'No cases yet.'}
        />
      )}
    </>
  )
  return (
    <section aria-label="Receivables" data-testid="receivables-panel">
      {/* An empty item list still shows the totals and filters, so it is content, not "empty". */}
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={content}>
        {content}
      </DataRegion>
    </section>
  )
}

function totalCount(data: Receivables): number {
  return Object.values(data.summary.counts).reduce((a, b) => a + b, 0)
}
