import { useTallySent } from '../../api/useTallySent'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { day } from '../../components/day'
import { EmptyState } from '../../components/EmptyState'
import { StockTakeover } from './StockTakeover'
import type { Signals } from './types'

/** The stock the program beside Tally sent last. */
export function TallyStock({ onChanged }: { onChanged: (signals: Signals) => void }) {
  const { state, data, error, reload } = useTallySent()
  return (
    <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
      {data?.stock ? (
        <StockTakeover
          path="/v1/connections/tally/stock"
          testId="tally-stock"
          onChanged={onChanged}
        >
          Tally sent {count(data.stock.rowCount, 'item')} on {day(data.stock.receivedAt)}. They
          become the newest stock count, true on that day.
        </StockTakeover>
      ) : (
        <EmptyState
          icon="stock"
          testId="tally-stock-none"
          title="Tally has sent no stock yet."
          hint="Run the program on the computer where Tally is open."
        />
      )}
    </DataRegion>
  )
}
