import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { Link } from 'react-router-dom'
import { StatusChip } from '../../components/StatusChip'
import { MATCH_CHIP_KIND } from './types'
import type { PaymentStatement } from './types'

const COUNT_CHIPS: { key: keyof PaymentStatement['counts']; label: string }[] = [
  { key: 'matched', label: 'Matched' },
  { key: 'amount-mismatch', label: 'Amount differs' },
  { key: 'unmatched', label: 'Unmatched' },
  { key: 'ambiguous', label: 'Ambiguous' },
  { key: 'split', label: 'Split' },
]

interface Props {
  items: PaymentStatement[]
}

export function PaymentStatementsTable({ items }: Props) {
  return (
    <TableContainer>
      <Table size="small" aria-label="Bank statements">
        <TableHead>
          <TableRow>
            {['File', 'Uploaded', 'Rows', 'Reconciliation'].map((name) => (
              <TableCell key={name}>{name}</TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {items.map((item) => (
            <TableRow key={item.statementId} data-testid="statement-row" hover>
              <TableCell>
                <Link to={`/payments/${item.statementId}`}>{item.originalName}</Link>
              </TableCell>
              <TableCell>{new Date(item.uploadedAt).toLocaleString()}</TableCell>
              <TableCell>{item.rowCount}</TableCell>
              <TableCell>
                <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap' }}>
                  {COUNT_CHIPS.filter(({ key }) => item.counts[key] > 0).map(({ key, label }) => (
                    <StatusChip
                      key={key}
                      kind={MATCH_CHIP_KIND[key]}
                      label={`${label}: ${item.counts[key]}`}
                    />
                  ))}
                </Stack>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
