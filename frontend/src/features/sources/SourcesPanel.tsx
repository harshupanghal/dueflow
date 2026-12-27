import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import { useEffect, useState } from 'react'
import { api } from '../../api/client'
import { useSession } from '../../api/session'
import { useCan } from '../../api/useCan'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'
import { SourceForm } from './SourceForm'
import { SourceRow } from './SourceRow'
import type { Sources } from './types'

/** Sheets outside DueFlow that this workspace reads. */
export function SourcesPanel() {
  const { me } = useSession()
  const mayManage = useCan(me?.allowedActions, 'manage-sources')
  const { state, data, error, reload } = useResource(() => api.get<Sources>('/v1/sources'), [])
  const [sources, setSources] = useState<Sources | undefined>(undefined)
  const [adding, setAdding] = useState(false)
  useEffect(() => setSources(data), [data])
  const rows = sources?.sources ?? []

  return (
    <section aria-labelledby="sources-title">
      <SectionHeader
        id="sources-title"
        title="Data sources"
        underTab
        hint="Link a Google Sheet or a CSV file, and bring in its newest rows with one press or every morning. DueFlow only reads it."
        action={
          mayManage && (
            <Button variant="contained" data-testid="source-add" onClick={() => setAdding(true)}>
              Link a sheet
            </Button>
          )
        }
      />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {sources && rows.length === 0 ? (
          <EmptyState
            icon="link"
            testId="no-sources"
            title="No sheet is linked yet."
            hint={
              mayManage
                ? 'Your stock count or work hours can stay in the sheet you already keep.'
                : 'Only an Owner can link one.'
            }
          />
        ) : (
          <Box component="ul" sx={{ listStyle: 'none', p: 0, m: 0 }}>
            {rows.map((s) => (
              <SourceRow key={s.sourceId} source={s} mayManage={mayManage} onChanged={setSources} />
            ))}
          </Box>
        )}
      </DataRegion>
      <SidePanel open={adding} title="Link a sheet" onClose={() => setAdding(false)}>
        <SourceForm
          onAdded={(next) => {
            setSources(next)
            setAdding(false)
          }}
        />
      </SidePanel>
    </section>
  )
}
