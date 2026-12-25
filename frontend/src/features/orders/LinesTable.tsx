import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import type { SalesOrder } from './types'

/** Each item ordered, what was sent, what is recorded as delivered and what is still to send. */
export function LinesTable({ lines, fileName }: Pick<SalesOrder, 'lines' | 'fileName'>) {
  return (
    <TableContainer>
      <Table size="small" aria-label="Items ordered">
        <TableHead>
          <TableRow>
            <TableCell>Item</TableCell>
            <TableCell>Description</TableCell>
            <TableCell>Unit</TableCell>
            <TableCell align="right">Ordered</TableCell>
            <TableCell align="right">Dispatched</TableCell>
            <TableCell align="right">Delivered</TableCell>
            <TableCell align="right">Still to send</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {lines.map((l) => (
            <TableRow
              key={l.item}
              title={`${fileName}, row ${l.fileRow}: ${l.source}`}
              data-testid="order-line"
            >
              <TableCell>{l.item}</TableCell>
              <TableCell>{l.description ?? '—'}</TableCell>
              <TableCell>{l.unit ?? '—'}</TableCell>
              <TableCell align="right">{l.ordered}</TableCell>
              <TableCell align="right">{l.dispatched}</TableCell>
              <TableCell align="right">{l.delivered}</TableCell>
              <TableCell align="right">{stillToSend(l.outstanding)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

function stillToSend(outstanding: string): string {
  return outstanding.startsWith('-') ? `0 (${outstanding.slice(1)} extra sent)` : outstanding
}
