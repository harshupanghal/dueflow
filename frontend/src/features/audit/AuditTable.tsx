import Box from '@mui/material/Box'
import { Link } from 'react-router-dom'
import { DataTable } from '../../components/DataTable'
import { StatusChip, StatusIcon } from '../../components/StatusChip'
import type { Column } from '../../components/useRows'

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
  const columns: Column<AuditItem>[] = [
    {
      id: 'what',
      header: 'What',
      width: '34%',
      cell: (item) => (
        <Box sx={{ fontWeight: 500, '&::first-letter': { textTransform: 'uppercase' } }}>
          {item.action.replace(/-/g, ' ')}
        </Box>
      ),
    },
    { id: 'when', header: 'When', cell: (item) => new Date(item.time).toLocaleString() },
    {
      id: 'who',
      header: 'Who',
      cell: (item) => (!item.actorId ? 'System' : item.actorId === myUserId ? 'You' : item.actorId),
    },
    {
      id: 'case',
      header: 'Case',
      cell: (item) =>
        item.caseId && (
          <Link to={`/cases/${item.caseId}`}>{caseNumbers[item.caseId] ?? 'Open case'}</Link>
        ),
    },
    {
      id: 'result',
      header: 'Result',
      cell: (item) =>
        item.outcome === 'success' ? (
          <StatusIcon kind="success" label="Success" />
        ) : (
          <StatusChip kind="danger" label={item.outcome} />
        ),
    },
  ]
  return (
    <DataTable
      label="Audit log"
      rows={items}
      columns={columns}
      rowKey={(item, index) => `${item.time}-${index}`}
      rowTestId="audit-row"
    />
  )
}
