import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { Link } from 'react-router-dom'
import { StatusChip } from '../../components/StatusChip'

export interface AuditItem {
  time: string
  actorId: string
  action: string
  caseId: string
  outcome: string
}

interface Props {
  items: AuditItem[]
  myUserId: string
  caseNumbers: Record<string, string>
}

export function AuditTable({ items, myUserId, caseNumbers }: Props) {
  return (
    <TableContainer>
      <Table size="small" aria-label="Audit log">
        <TableHead>
          <TableRow>
            {['When', 'Who', 'What', 'Case', 'Result'].map((name) => (
              <TableCell key={name}>{name}</TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {items.map((item, index) => (
            <TableRow key={`${item.time}-${index}`} data-testid="audit-row" hover>
              <TableCell>{new Date(item.time).toLocaleString()}</TableCell>
              <TableCell>
                {!item.actorId ? 'System' : item.actorId === myUserId ? 'You' : item.actorId}
              </TableCell>
              <TableCell sx={{ '&::first-letter': { textTransform: 'uppercase' } }}>
                {item.action.replace(/-/g, ' ')}
              </TableCell>
              <TableCell>
                {item.caseId && (
                  <Link to={`/cases/${item.caseId}`}>
                    {caseNumbers[item.caseId] ?? 'Open case'}
                  </Link>
                )}
              </TableCell>
              <TableCell sx={{ textTransform: 'capitalize', color: 'text.secondary' }}>
                {item.outcome === 'success' ? (
                  item.outcome
                ) : (
                  <StatusChip kind="danger" label={item.outcome} />
                )}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
