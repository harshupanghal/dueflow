import { DataRegion } from '../components/DataRegion'
import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { CentresPanel } from '../features/signals/CentresPanel'
import { MaterialsPanel } from '../features/signals/MaterialsPanel'
import { UnknownsPanel } from '../features/signals/UnknownsPanel'
import { useSignals } from '../features/signals/useSignals'
import { uncheckedCount } from '../features/signals/words'

export default function StockPage() {
  const { state, signals, error, reload, setSignals } = useSignals()
  return (
    <>
      <PageHeader
        title="Stock and capacity"
        description="Whether material or working hours could hold up a customer order."
      />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {signals && (
          <PageTabs
            label="Stock and capacity"
            tabs={[
              {
                id: 'material',
                label: 'Material',
                content: <MaterialsPanel signals={signals} onChanged={setSignals} />,
              },
              {
                id: 'capacity',
                label: 'Production capacity',
                content: <CentresPanel signals={signals} onChanged={setSignals} />,
              },
              {
                id: 'not-checked',
                label: `Not checked (${uncheckedCount(signals.unknowns)})`,
                content: <UnknownsPanel unknowns={signals.unknowns} />,
              },
            ]}
          />
        )}
      </DataRegion>
    </>
  )
}
