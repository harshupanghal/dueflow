import { useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import { EmptyState } from '../../components/EmptyState'
import { ErrorLine } from '../../components/Field'
import { Records } from '../../components/Records'
import { RowLink } from '../../components/RowLink'
import { StatusChip } from '../../components/StatusChip'
import { TableSkeleton } from '../../components/TableSkeleton'
import type { Column } from '../../components/useRows'

interface Waiting {
  approvalId: string
  caseId: string
  caseNumber: string
  buyerName: string
  requestedAt: string
}

const COLUMNS: Column<Waiting>[] = [
  {
    id: 'case',
    header: 'Case',
    width: '40%',
    cell: (a) => (
      <RowLink
        to={`/cases/${a.caseId}`}
        testId={`approval-item-${a.caseNumber}`}
        detail={a.buyerName}
      >
        {a.caseNumber}
      </RowLink>
    ),
  },
  {
    id: 'since',
    header: 'Waiting since',
    sortBy: (a) => a.requestedAt,
    cell: (a) => new Date(a.requestedAt).toLocaleString(),
  },
  {
    id: 'state',
    header: 'State',
    cell: () => <StatusChip kind="warning" label="Waiting for the Owner" />,
  },
]

/** Messages waiting for the Owner, oldest first. Review and approval happen on the case. */
export function ApprovalQueue() {
  const [items, setItems] = useState<Waiting[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .get<{ items: Waiting[] }>('/v1/approvals')
      .then((d) => setItems(d.items))
      .catch((e) => setError(errorText(e)))
  }, [])

  return (
    <>
      <ErrorLine message={error} />
      {items === null && !error && <TableSkeleton />}
      {items?.length === 0 && (
        <EmptyState
          icon="approvals"
          title="Nothing is waiting for approval."
          hint="When someone asks for a message to be approved, it appears here."
        />
      )}
      {items !== null && items.length > 0 && (
        <Records
          label="Messages waiting for approval"
          rows={items}
          columns={COLUMNS}
          rowKey={(a) => a.approvalId}
          rowTestId="approval-row"
          search={{ hint: 'Case or buyer', text: (a) => `${a.caseNumber} ${a.buyerName}` }}
        />
      )}
    </>
  )
}
