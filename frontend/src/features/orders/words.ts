import type { ChipKind } from '../../theme/tokens'
import type { Milestone, OrderSummary, Reason } from './types'

export const STATES: Record<OrderSummary['state'], [ChipKind, string]> = {
  attention: ['danger', 'Needs attention'],
  unknown: ['warning', 'No promised date'],
  clear: ['success', 'Nothing late'],
  delivered: ['success', 'Delivered'],
}

export const STEP_NAMES: Record<Milestone['kind'], string> = {
  'material-ready': 'Material ready',
  'production-done': 'Production finished',
  'inspection-done': 'Inspection passed',
}

/** A missing person is said where one is chosen, so it needs no line of its own. */
export const UNKNOWNS: Partial<Record<OrderSummary['unknowns'][number], string>> = {
  'due-date': 'No promised date is recorded, so DueFlow cannot say whether this is late.',
  'supply-date': 'A supplier order it waits for has no expected date.',
  'shared-stock':
    'Another order needs some of the same material, and both may be counting the same stock. Import a stock count on the Stock page to share it between them.',
}

const days = (count: number | null) => (count === 1 ? '1 day' : `${count ?? 0} days`)
const step = (kind: string | null) => STEP_NAMES[kind as Milestone['kind']] ?? kind

/** One reason in words. The backend decided it and counted the days; nothing is worked out here. */
export function reasonText({ kind, subject, days: count, quantity }: Reason): string {
  const texts: Record<Reason['kind'], string> = {
    'dispatch-overdue': `Not fully dispatched, ${days(count)} past the promised date`,
    'delivery-unconfirmed': `Dispatched, but no delivery is recorded ${days(count)} past the promised date`,
    'milestone-overdue': `${step(subject)}: planned date passed ${days(count)} ago`,
    'milestone-after-due': `${step(subject)}: planned ${days(count)} after the promised date`,
    'material-short': `${subject} is short by ${quantity}, counting stock and linked supplier orders`,
    'supply-overdue': `Supplier order ${subject} is ${days(count)} overdue`,
    'supply-late': `Supplier order ${subject} is expected ${days(count)} after the material is needed`,
    'capacity-short': `${subject} lacks ${quantity} hours for all the work promised by this date`,
  }
  return texts[kind]
}
