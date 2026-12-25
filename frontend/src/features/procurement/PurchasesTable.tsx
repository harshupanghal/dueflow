import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { Records } from '../../components/Records'
import { RowLink } from '../../components/RowLink'
import type { Column, View } from '../../components/useRows'
import type { PurchaseList } from './types'

type Purchase = PurchaseList['items'][number]

const VIEWS: View<Purchase>[] = [
  { id: 'no-quotation', label: 'No quotation yet', match: (p) => p.quotationCount === 0 },
  {
    id: 'no-order',
    label: 'Quoted, not ordered',
    match: (p) => p.quotationCount > 0 && p.orderCount === 0,
  },
  { id: 'ordered', label: 'Ordered', match: (p) => p.orderCount > 0 },
]

const none = (n: number) => (n === 0 ? 'None' : n)

const COLUMNS: Column<Purchase>[] = [
  {
    id: 'purchase',
    header: 'Purchase',
    width: '46%',
    sortBy: (p) => p.title,
    cell: (p) => <RowLink to={`/procurement/${p.purchaseId}`}>{p.title}</RowLink>,
  },
  {
    id: 'quotations',
    header: 'Quotations',
    right: true,
    sortBy: (p) => p.quotationCount,
    cell: (p) => none(p.quotationCount),
  },
  {
    id: 'orders',
    header: 'Orders checked',
    right: true,
    sortBy: (p) => p.orderCount,
    cell: (p) => none(p.orderCount),
  },
  {
    id: 'started',
    header: 'Started',
    right: true,
    sortBy: (p) => p.createdAt,
    cell: (p) => new Date(p.createdAt).toLocaleDateString(),
  },
]

export function PurchasesTable() {
  const { state, data, error, reload } = useResource(
    () => api.get<PurchaseList>('/v1/procurement/purchases'),
    [],
  )
  return (
    <DataRegion
      state={state}
      error={error}
      onRetry={reload}
      emptyPrompt={
        <EmptyState
          icon="procurement"
          title="No purchases yet."
          hint="Name what you are buying, then add each supplier's quotation as a CSV file."
          testId="purchases-empty"
        />
      }
    >
      <Records
        label="Purchases"
        rows={data?.items ?? []}
        columns={COLUMNS}
        rowKey={(p) => p.purchaseId}
        rowTestId="purchase-row"
        search={{ hint: 'What is bought', text: (p) => p.title }}
        views={VIEWS}
      />
    </DataRegion>
  )
}
