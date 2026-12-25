import Stack from '@mui/material/Stack'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { CustomersPanel } from './CustomersPanel'
import { MarginPanel } from './MarginPanel'
import { RepeatsPanel } from './RepeatsPanel'
import type { Patterns } from './types'

/** What the recorded history shows about customers, costs and what keeps going wrong. */
export function PatternsPanel() {
  const { state, data, error, reload } = useResource(
    () => api.get<Patterns>('/v1/insights/patterns'),
    [],
  )
  return (
    <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
      {data && (
        <Stack spacing={4}>
          <CustomersPanel patterns={data} />
          <MarginPanel patterns={data} />
          <RepeatsPanel repeats={data.repeats} />
        </Stack>
      )}
    </DataRegion>
  )
}
