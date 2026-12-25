import { Panel } from '../../components/Panel'
import { OrderMargins } from './OrderMargins'
import { PriceMoves } from './PriceMoves'
import type { Patterns } from './types'

/** Bought prices that moved, and bought material against what an order was invoiced for. */
export function MarginPanel({ patterns }: { patterns: Patterns }) {
  return (
    <>
      <Panel>
        <PriceMoves moves={patterns.prices} />
      </Panel>
      <Panel>
        <OrderMargins margins={patterns.margins} />
      </Panel>
    </>
  )
}
