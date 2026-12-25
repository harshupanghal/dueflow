import Stack from '@mui/material/Stack'
import { DataRegion } from '../components/DataRegion'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { CentresPanel } from '../features/signals/CentresPanel'
import { MaterialsPanel } from '../features/signals/MaterialsPanel'
import { UnknownsPanel } from '../features/signals/UnknownsPanel'
import { useSignals } from '../features/signals/useSignals'

export default function StockPage() {
  const { state, signals, error, reload, setSignals } = useSignals()
  return (
    <>
      <PageHeader
        title="Stock and capacity"
        description="Whether material or working hours could hold up a customer order, from the lists you import."
      />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {signals && (
          <Stack spacing={4}>
            <Panel>
              <MaterialsPanel signals={signals} onChanged={setSignals} />
            </Panel>
            <Panel>
              <CentresPanel signals={signals} onChanged={setSignals} />
            </Panel>
            <Panel>
              <UnknownsPanel unknowns={signals.unknowns} />
            </Panel>
          </Stack>
        )}
      </DataRegion>
    </>
  )
}
