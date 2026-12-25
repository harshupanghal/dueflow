import { DataTable } from '../../components/DataTable'
import { Detail } from '../../components/RowLink'
import { StackBar } from '../../components/StackBar'
import type { Column } from '../../components/useRows'
import { neutrals, series } from '../../theme/tokens'
import type { SalesOrder } from './types'

type Line = SalesOrder['lines'][number]

const isExtra = (outstanding: string) => outstanding.startsWith('-')

const COLUMNS: Column<Line>[] = [
  {
    id: 'item',
    header: 'Item',
    width: '28%',
    cell: (l) => (
      <>
        <strong>{l.unit ? `${l.item} (${l.unit})` : l.item}</strong>
        {l.description && <Detail>{l.description}</Detail>}
      </>
    ),
  },
  {
    id: 'progress',
    header: 'Sent so far',
    width: '20%',
    hide: 'phone',
    cell: (l) => (
      <StackBar
        parts={[
          { label: 'Dispatched', value: l.dispatched, color: series.held },
          { label: 'Still to send', value: l.outstanding, color: neutrals.hairline },
        ]}
      />
    ),
  },
  { id: 'ordered', header: 'Ordered', right: true, cell: (l) => l.ordered },
  { id: 'dispatched', header: 'Dispatched', right: true, cell: (l) => l.dispatched },
  { id: 'delivered', header: 'Delivered', right: true, cell: (l) => l.delivered },
  {
    id: 'left',
    header: 'Still to send',
    right: true,
    cell: (l) =>
      isExtra(l.outstanding) ? `0 (${l.outstanding.slice(1)} extra sent)` : l.outstanding,
  },
]

/** Each item ordered, what was sent, what is recorded as delivered and what is still to send. */
export function LinesTable({ lines, fileName }: Pick<SalesOrder, 'lines' | 'fileName'>) {
  return (
    <DataTable
      label="Items ordered"
      rows={lines}
      columns={COLUMNS}
      rowKey={(l) => l.item}
      rowTestId="order-line"
      rowTitle={(l) => `${fileName}, row ${l.fileRow}: ${l.source}`}
    />
  )
}
