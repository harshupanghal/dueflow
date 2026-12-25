import type { components } from '../api/schema'
import { StatusChip } from './StatusChip'
import type { ChipKind } from '../theme/tokens'

type Timing = Pick<components['schemas']['DeliveryView'], 'status' | 'timing' | 'daysLate'>

const days = (count: number) => (count === 1 ? '1 day' : `${count} days`)

function describe({ status, timing, daysLate }: Timing): [ChipKind, string] {
  const late = daysLate ?? 0
  if (timing === 'late') return ['warning', `Delivered ${days(late)} late`]
  if (timing === 'overdue') return ['danger', `Overdue by ${days(late)}`]
  if (timing === 'on-time')
    return ['success', late < 0 ? `Delivered ${days(-late)} early` : 'Delivered on time']
  if (status === 'received') return ['success', 'Delivered']
  return ['neutral', status === 'part-received' ? 'Part delivered' : 'Not delivered yet']
}

/** How an order's delivery stands, in the backend's words: it alone decides what is late. */
export function DeliveryChip({ delivery }: { delivery: Timing }) {
  const [kind, label] = describe(delivery)
  return <StatusChip kind={kind} label={label} />
}
