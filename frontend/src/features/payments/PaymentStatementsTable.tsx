import Box from '@mui/material/Box'
import { count } from '../../components/count'
import { Records } from '../../components/Records'
import { RowLink } from '../../components/RowLink'
import { StatusChip } from '../../components/StatusChip'
import type { Column } from '../../components/useRows'
import { MATCH_CHIP_KIND, MATCH_LABELS } from './types'
import type { PaymentMatchStatus, PaymentStatement } from './types'

const STATUSES = Object.keys(MATCH_LABELS) as PaymentMatchStatus[]

const COLUMNS: Column<PaymentStatement>[] = [
  {
    id: 'file',
    header: 'File',
    width: '34%',
    sortBy: (s) => s.originalName,
    cell: (s) => (
      <RowLink to={`/payments/${s.statementId}`} detail={count(s.rowCount, 'row')}>
        {s.originalName}
      </RowLink>
    ),
  },
  {
    id: 'match',
    header: 'Reconciliation',
    cell: (s) => (
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1.5 }}>
        {STATUSES.filter((status) => s.counts[status] > 0).map((status) => (
          <StatusChip
            key={status}
            kind={MATCH_CHIP_KIND[status]}
            label={`${MATCH_LABELS[status]}: ${s.counts[status]}`}
          />
        ))}
      </Box>
    ),
  },
  {
    id: 'uploaded',
    header: 'Uploaded',
    right: true,
    sortBy: (s) => s.uploadedAt,
    cell: (s) => new Date(s.uploadedAt).toLocaleString(),
  },
]

export function PaymentStatementsTable({ items }: { items: PaymentStatement[] }) {
  return (
    <Records
      label="Bank statements"
      rows={items}
      columns={COLUMNS}
      rowKey={(s) => s.statementId}
      rowTestId="statement-row"
      search={{ hint: 'File name', text: (s) => s.originalName }}
    />
  )
}
