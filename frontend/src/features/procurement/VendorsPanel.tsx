import Box from '@mui/material/Box'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { ConnectedImport } from '../../components/ConnectedImport'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { Records } from '../../components/Records'
import { RowLink } from '../../components/RowLink'
import { ZohoCompanies } from '../../components/ZohoCompanies'
import type { Column, View } from '../../components/useRows'
import { TIMING_LABELS, TIMINGS } from './timings'
import type { VendorList } from './types'

type Vendor = VendorList['items'][number]
type Timing = (typeof TIMINGS)[number]

const BAD: Timing[] = ['late', 'overdue']

const VIEWS: View<Vendor>[] = [
  { id: 'overdue', label: 'Overdue now', match: (v) => v.deliveries.overdue > 0 },
  { id: 'late', label: 'Was late before', match: (v) => v.deliveries.late > 0 },
  { id: 'no-orders', label: 'No orders yet', match: (v) => v.orderCount === 0 },
]

const COLUMNS: Column<Vendor>[] = [
  {
    id: 'supplier',
    header: 'Supplier',
    width: '28%',
    sortBy: (v) => v.name,
    cell: (v) => <RowLink to={`/procurement/vendors/${v.vendorId}`}>{v.name}</RowLink>,
  },
  {
    id: 'quotations',
    header: 'Quotations',
    right: true,
    sortBy: (v) => v.quotationCount,
    cell: (v) => v.quotationCount,
  },
  {
    id: 'orders',
    header: 'Orders',
    right: true,
    sortBy: (v) => v.orderCount,
    cell: (v) => v.orderCount,
  },
  ...TIMINGS.map((t): Column<Vendor> => ({
    id: t,
    header: TIMING_LABELS[t],
    right: true,
    sortBy: (v) => v.deliveries[t],
    // A nought is there to be read past; what went wrong is what a person looks for.
    cell: (v) => (
      <Box
        component="span"
        sx={
          v.deliveries[t] === 0
            ? { color: 'text.secondary' }
            : BAD.includes(t)
              ? { color: 'error.main', fontWeight: 600 }
              : undefined
        }
      >
        {v.deliveries[t]}
      </Box>
    ),
  })),
]

/** Every supplier with its orders counted by how delivery went. */
export function VendorsPanel() {
  const { state, data, error, reload } = useResource(
    () => api.get<VendorList>('/v1/procurement/vendors'),
    [],
  )
  return (
    <>
      <Box
        sx={{ display: 'flex', justifyContent: 'flex-end', mb: 4, '&:empty': { display: 'none' } }}
      >
        <ConnectedImport
          kind="zoho"
          title="Add from Zoho Books"
          hint="Your vendors there become suppliers here."
          testId="zoho-vendors"
        >
          {() => <ZohoCompanies kind="vendor" one="supplier" onAdded={reload} />}
        </ConnectedImport>
      </Box>
      <DataRegion
        state={state}
        error={error}
        onRetry={reload}
        emptyPrompt={
          <EmptyState
            icon="procurement"
            title="No suppliers yet."
            hint="A supplier appears here with the first quotation you add."
            testId="vendors-empty"
          />
        }
      >
        <Records
          label="Suppliers"
          rows={data?.items ?? []}
          columns={COLUMNS}
          rowKey={(v) => v.vendorId}
          rowTestId="vendor-row"
          search={{ hint: 'Supplier', text: (v) => v.name }}
          views={VIEWS}
        />
      </DataRegion>
    </>
  )
}
