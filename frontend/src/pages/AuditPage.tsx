import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useSession } from '../api/session'
import { EmptyState } from '../components/EmptyState'
import { ErrorLine } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { AuditTable } from '../features/audit/AuditTable'
import { useAuditLog } from '../features/audit/useAuditLog'

export default function AuditPage() {
  const { me } = useSession()
  const { items, caseNumbers, nextCursor, loading, error, loadMore } = useAuditLog()
  return (
    <>
      <PageHeader
        title="Audit log"
        description="Who did what, and when. Entries cannot be edited."
      />
      <ErrorLine message={error} />
      {loading && <Typography role="status">Loading…</Typography>}
      {!loading && !error && items.length === 0 && (
        <EmptyState icon="audit" title="Nothing recorded yet." />
      )}
      {items.length > 0 && (
        <Panel>
          <AuditTable items={items} myUserId={me?.userId ?? ''} caseNumbers={caseNumbers} />
        </Panel>
      )}
      {nextCursor && <Button onClick={loadMore}>Show older entries</Button>}
    </>
  )
}
