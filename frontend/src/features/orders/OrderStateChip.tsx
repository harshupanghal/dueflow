import { StatusChip } from '../../components/StatusChip'
import type { OrderSummary } from './types'
import { STATES } from './words'

export function OrderStateChip({ state }: { state: OrderSummary['state'] }) {
  const [kind, label] = STATES[state]
  return <StatusChip kind={kind} label={label} />
}
