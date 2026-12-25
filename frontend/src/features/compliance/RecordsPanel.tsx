import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { RecordForm } from './RecordForm'
import { RecordItem } from './RecordItem'
import type { RecordList } from './types'
import { count } from '../../components/count'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'

/** Certificates, licences and other records with an end date, the ones that need work first. */
export function RecordsPanel() {
  const { state, data, error, reload } = useResource(
    () => api.get<RecordList>('/v1/compliance/records'),
    [],
  )
  const [changed, setChanged] = useState<RecordList | null>(null)
  const [adding, setAdding] = useState(false)
  const records = (changed ?? data)?.records ?? []
  const waiting = records.filter((r) => r.status !== 'valid').length

  return (
    <section aria-labelledby="records-title">
      <SectionHeader
        id="records-title"
        title="Company and supplier records"
        underTab
        hint={
          data && (
            <span data-testid="records-summary">
              {records.length === 0
                ? 'List the licences, certificates and other records you must keep valid. DueFlow follows their end dates; it does not know which ones the law or a buyer asks for.'
                : `${count(records.length, 'record')}, ${waiting === 0 ? 'all valid.' : `${waiting} to look at.`}`}
            </span>
          )
        }
        action={
          data && (
            <Button variant="outlined" data-testid="record-add" onClick={() => setAdding(true)}>
              Add a record
            </Button>
          )
        }
      />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
          {records.map((r) => (
            <RecordItem key={r.requiredId} record={r} onChanged={setChanged} />
          ))}
        </Box>
      </DataRegion>
      <SidePanel open={adding} title="Add a record" onClose={() => setAdding(false)}>
        <RecordForm
          onSaved={(saved) => {
            setAdding(false)
            setChanged(saved)
          }}
          onCancel={() => setAdding(false)}
        />
      </SidePanel>
    </section>
  )
}
