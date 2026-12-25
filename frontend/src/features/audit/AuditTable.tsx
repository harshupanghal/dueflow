import Box from '@mui/material/Box'
import { Link } from 'react-router-dom'
import { DataTable } from '../../components/DataTable'
import { StatusChip, StatusIcon } from '../../components/StatusChip'
import type { Column } from '../../components/useRows'
import { pageOf } from './words'
import type { AuditItem } from './words'

interface Props {
  items: AuditItem[]
  myUserId: string
}

export function AuditTable({ items, myUserId }: Props) {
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
    {
      id: 'about',
      header: 'About',
      width: '26%',
      cell: ({ subject }) => {
        const page = subject && pageOf(subject)
        return page ? <Link to={page}>{subject.name}</Link> : subject?.name
      },
    },
    {
      id: 'who',
      header: 'Who',
      cell: (item) => (item.actorId === myUserId ? 'You' : (item.actorName ?? 'System')),
    },
    { id: 'when', header: 'When', cell: (item) => new Date(item.time).toLocaleString() },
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
