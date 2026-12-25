import Button from '@mui/material/Button'
import { useSession } from '../api/session'
import { DataRegion } from '../components/DataRegion'
import { EmptyState } from '../components/EmptyState'
import { ErrorMessage } from '../components/ErrorMessage'
import { PageHeader } from '../components/PageHeader'
import { AuditFilters } from '../features/audit/AuditFilters'
import { AuditTable } from '../features/audit/AuditTable'
import { useAuditLog } from '../features/audit/useAuditLog'

export default function AuditPage() {
  const { me } = useSession()
  const log = useAuditLog()
  const narrowed = Object.values(log.narrowed).some(Boolean)
  return (
    <>
      <PageHeader
        title="Audit log"
        description="Everything that happened in this workspace, and who did it. Entries cannot be edited."
      />
      {(log.people.length > 0 || narrowed) && (
        <AuditFilters narrowed={log.narrowed} people={log.people} onNarrow={log.narrow} />
      )}
      <DataRegion
        state={log.state}
        error={log.error}
        onRetry={log.reload}
        emptyPrompt={
          <EmptyState
            icon="audit"
            title={narrowed ? 'Nothing matches.' : 'Nothing recorded yet.'}
            hint={narrowed && 'Choose another part of the business or another person.'}
          />
        }
      >
        <AuditTable items={log.data ?? []} myUserId={me?.userId ?? ''} />
        {log.error !== null && <ErrorMessage error={log.error} />}
        {log.hasMore && (
          <Button
            variant="outlined"
            onClick={log.loadMore}
            disabled={log.loadingMore}
            sx={{ mt: 5 }}
          >
            Show older entries
          </Button>
        )}
      </DataRegion>
    </>
  )
}
