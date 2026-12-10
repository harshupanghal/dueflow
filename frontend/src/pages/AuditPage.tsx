import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useSession } from '../api/session'
import { ErrorLine } from '../components/Field'
import { AuditTable } from '../features/audit/AuditTable'
import { useAuditLog } from '../features/audit/useAuditLog'

export default function AuditPage() {
  const { me } = useSession()
  const { items, caseNumbers, nextCursor, loading, error, loadMore } = useAuditLog()
  return (
    <>
      <Typography variant="h5" component="h1" gutterBottom>
        Audit log
      </Typography>
      <ErrorLine message={error} />
      {loading && <Typography role="status">Loading…</Typography>}
      {!loading && !error && items.length === 0 && <Typography>Nothing recorded yet.</Typography>}
      {items.length > 0 && (
        <AuditTable items={items} myUserId={me?.userId ?? ''} caseNumbers={caseNumbers} />
      )}
      {nextCursor && <Button onClick={loadMore}>Show older entries</Button>}
    </>
  )
}
