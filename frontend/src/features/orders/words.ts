import type { ChipKind } from '../../theme/tokens'
import type { OrderSummary } from './types'

export const STATES: Record<OrderSummary['state'], [ChipKind, string]> = {
  attention: ['danger', 'Needs attention'],
  unknown: ['warning', 'No promised date'],
  clear: ['success', 'Nothing late'],
  delivered: ['success', 'Delivered'],
}

/** A missing person is said where one is chosen, so it needs no line of its own. */
export const UNKNOWNS: Partial<Record<OrderSummary['unknowns'][number], string>> = {
  'due-date': 'No promised date is recorded, so DueFlow cannot say whether this is late.',
  'supply-date': 'A supplier order it waits for has no expected date.',
  'shared-stock':
    'Another order needs some of the same material, and both may be counting the same stock. Import a stock count on the Stock page to share it between them.',
}
