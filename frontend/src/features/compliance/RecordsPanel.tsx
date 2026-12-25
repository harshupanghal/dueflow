import Button from '@mui/material/Button'
import Link from '@mui/material/Link'
import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { Records } from '../../components/Records'
import { standingLabel } from '../../components/recordWords'
import { Detail, RowLink } from '../../components/RowLink'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'
import { StatusChip } from '../../components/StatusChip'
import type { Column, View } from '../../components/useRows'
import { RecordDetail } from './RecordDetail'
import { RecordForm } from './RecordForm'
import type { RecordList, RequiredRecord } from './types'

const VIEWS: View<RequiredRecord>[] = [
  { id: 'open', label: 'To look at', match: (r) => r.status !== 'valid' },
  { id: 'company', label: 'Your company', match: (r) => !r.vendorName },
  { id: 'suppliers', label: 'Suppliers', match: (r) => Boolean(r.vendorName) },
]

/** Certificates, licences and other records with an end date, the ones that need work first. */
export function RecordsPanel() {
  const { state, data, error, reload } = useResource(
    () => api.get<RecordList>('/v1/compliance/records'),
    [],
  )
  const [changed, setChanged] = useState<RecordList | null>(null)
  const [panel, setPanel] = useState<'add' | 'read' | null>(null)
  const [openedId, setOpenedId] = useState('')
  const records = (changed ?? data)?.records ?? []
  const waiting = records.filter((r) => r.status !== 'valid').length
  const opened = records.find((r) => r.requiredId === openedId)
  const columns: Column<RequiredRecord>[] = [
    {
      id: 'record',
      header: 'Record',
      width: '34%',
      sortBy: (r) => r.name,
      cell: (r) => (
        <RowLink
          testId="record-open"
          detail={r.vendorName ?? 'Your company'}
          onOpen={() => {
            setOpenedId(r.requiredId)
            setPanel('read')
          }}
        >
          {r.name}
        </RowLink>
      ),
    },
    {
      id: 'standing',
      header: 'Standing',
      sortBy: (r) => r.days,
      cell: (r) => <StatusChip {...standingLabel(r)} />,
    },
    { id: 'copy', header: 'Newest copy', width: '28%', cell: (r) => <NewestCopy record={r} /> },
    {
      id: 'reminder',
      header: 'Reminder',
      hide: 'phone',
      cell: (r) =>
        r.status === 'valid' && r.on === null
          ? 'Not needed'
          : `${count(r.remindDays, 'day')} before it ends`,
    },
  ]

  function show(saved: RecordList) {
    setChanged(saved)
    setPanel(null)
  }

  return (
    <section aria-labelledby="records-title">
      <SectionHeader
        id="records-title"
        title="Company and supplier records"
        underTab
        hint={
          data &&
          records.length > 0 && (
            <span data-testid="records-summary">
              {count(records.length, 'record')},{' '}
              {waiting === 0 ? 'all valid.' : `${waiting} to look at.`}
            </span>
          )
        }
        action={
          data && (
            <Button variant="outlined" data-testid="record-add" onClick={() => setPanel('add')}>
              Add a record
            </Button>
          )
        }
      />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {records.length === 0 ? (
          <EmptyState
            icon="records"
            title="No records yet."
            hint="List the licences, certificates and other records you must keep valid. DueFlow follows their end dates; it does not know which ones the law or a buyer asks for."
          />
        ) : (
          <Records
            label="Records"
            rows={records}
            columns={columns}
            rowKey={(r) => r.requiredId}
            rowTestId="record-item"
            search={{ hint: 'Record or supplier', text: (r) => `${r.name} ${r.vendorName ?? ''}` }}
            views={VIEWS}
          />
        )}
      </DataRegion>
      <SidePanel open={panel === 'add'} title="Add a record" onClose={() => setPanel(null)}>
        <RecordForm onSaved={show} onCancel={() => setPanel(null)} />
      </SidePanel>
      <SidePanel
        open={panel === 'read' && opened !== undefined}
        title={opened?.name ?? ''}
        hint={opened?.vendorName ? `Record of ${opened.vendorName}` : 'Record of your company'}
        onClose={() => setPanel(null)}
      >
        {opened && <RecordDetail key={openedId} record={opened} onChanged={setChanged} />}
      </SidePanel>
    </section>
  )
}

function NewestCopy({ record }: { record: RequiredRecord }) {
  const [newest, ...older] = record.copies
  if (!newest) return null
  return (
    <>
      <Link href={`/v1/compliance/copies/${newest.copyId}/file`} download>
        {newest.fileName}
      </Link>
      {(newest.number || older.length > 0) && (
        <Detail>
          {[newest.number && `Number ${newest.number}`, older.length > 0 && `${older.length} older`]
            .filter(Boolean)
            .join(', ')}
        </Detail>
      )}
    </>
  )
}
