import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { Panel } from '../../components/Panel'
import { RecordForm } from './RecordForm'
import { RecordItem } from './RecordItem'
import type { RecordList } from './types'
import { count } from '../../components/count'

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
    <Panel>
      <section aria-labelledby="records-title">
        <Stack
          direction="row"
          spacing={2}
          useFlexGap
          sx={{ alignItems: 'center', flexWrap: 'wrap', mb: 2 }}
        >
          <Typography id="records-title" variant="h6" component="h2" sx={{ flexGrow: 1 }}>
            Company and supplier records
          </Typography>
          {data && !adding && (
            <Button variant="outlined" data-testid="record-add" onClick={() => setAdding(true)}>
              Add a record
            </Button>
          )}
        </Stack>
        {adding && (
          <RecordForm
            onSaved={(saved) => {
              setAdding(false)
              setChanged(saved)
            }}
            onCancel={() => setAdding(false)}
          />
        )}
        <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
          <Typography data-testid="records-summary" sx={{ mb: 3, maxWidth: '75ch' }}>
            {records.length === 0
              ? 'List the licences, certificates and other records you must keep valid. DueFlow follows their end dates; it does not know which ones the law or a buyer asks for.'
              : `${count(records.length, 'record')}, ${waiting === 0 ? 'all valid.' : `${waiting} to look at.`}`}
          </Typography>
          <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
            {records.map((r) => (
              <RecordItem key={r.requiredId} record={r} onChanged={setChanged} />
            ))}
          </Box>
        </DataRegion>
      </section>
    </Panel>
  )
}
