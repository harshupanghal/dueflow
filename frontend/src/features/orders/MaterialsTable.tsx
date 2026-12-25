import Typography from '@mui/material/Typography'
import { Records } from '../../components/Records'
import { Detail } from '../../components/RowLink'
import { StatusChip } from '../../components/StatusChip'
import type { Column, View } from '../../components/useRows'
import type { ChipKind } from '../../theme/tokens'
import type { Material, SalesOrder } from './types'

const STATUSES: Record<Material['status'], [ChipKind, string]> = {
  ready: ['success', 'In hand'],
  coming: ['info', 'Coming'],
  short: ['danger', 'Short'],
}

const VIEWS: View<Material>[] = (['short', 'coming', 'ready'] as const).map((status) => ({
  id: status,
  label: STATUSES[status][1],
  match: (m) => m.status === status,
}))

const COLUMNS: Column<Material>[] = [
  {
    id: 'item',
    header: 'Item',
    width: '24%',
    sortBy: (m) => m.item,
    cell: (m) => <strong>{m.unit ? `${m.item} (${m.unit})` : m.item}</strong>,
  },
  {
    id: 'status',
    header: 'Status',
    cell: (m) => <StatusChip kind={STATUSES[m.status][0]} label={STATUSES[m.status][1]} />,
  },
  {
    id: 'short',
    header: 'Short',
    right: true,
    sortBy: (m) => Number(m.short),
    cell: (m) => m.short,
  },
  { id: 'needed', header: 'Needed', right: true, cell: (m) => m.needed },
  {
    id: 'stock',
    header: 'From stock',
    right: true,
    cell: (m) => (
      <>
        {m.available}
        <Detail>{m.counted === null ? 'from this list' : `of ${m.counted} counted`}</Detail>
      </>
    ),
  },
  { id: 'arrived', header: 'Received since', right: true, cell: (m) => m.arrived },
  { id: 'coming', header: 'Still coming', right: true, cell: (m) => m.coming },
]

export function MaterialsTable({ materials }: { materials: NonNullable<SalesOrder['materials']> }) {
  return (
    <>
      {materials.settledOn && (
        <Typography sx={{ mb: 4 }} data-testid="materials-settled">
          Material was recorded as ready or used on {materials.settledOn}, so shortages in this
          older list are not raised above.
        </Typography>
      )}
      <Records
        label="Material needed"
        rows={materials.items}
        columns={COLUMNS}
        rowKey={(m) => m.item}
        rowTestId="material-row"
        rowTitle={(m) => `${materials.fileName}, row ${m.fileRow}`}
        search={{ hint: 'Item', text: (m) => m.item }}
        views={VIEWS}
      />
      <Typography variant="body2" color="textSecondary" sx={{ mt: 4, maxWidth: '75ch' }}>
        Needs from {materials.fileName}, counted {materials.asOf}. Stock, deliveries since and what
        linked supplier orders still owe are shared with other orders, the earliest promise first.
        Item code and unit must match.
      </Typography>
    </>
  )
}
