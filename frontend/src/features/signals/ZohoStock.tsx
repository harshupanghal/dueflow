import { StockTakeover } from './StockTakeover'
import type { Signals } from './types'

/** The stock on hand in Zoho Books, taken over as today's count. */
export function ZohoStock({ onChanged }: { onChanged: (signals: Signals) => void }) {
  return (
    <StockTakeover path="/v1/connections/zoho/stock" testId="zoho-stock" onChanged={onChanged}>
      The stock on hand of every active item becomes the newest stock count, true today. Items Zoho
      Books keeps no count of are left out.
    </StockTakeover>
  )
}
