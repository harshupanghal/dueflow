import { STEP_NAMES } from '../../components/orderReasons'
import { DOCUMENTS } from '../../components/recordWords'
import type { Margins, PeriodName, Repeat } from './types'

const EXCEPTIONS: Record<string, string> = {
  'quantity-mismatch': 'Quantity does not agree',
  'amount-mismatch': 'Amount does not agree',
  'reference-mismatch': 'Reference does not agree',
  'arithmetic-error': 'Arithmetic on the invoice is wrong',
  'date-issue': 'Dates do not fit',
  'payment-discrepancy': 'Payment does not fit the invoice',
}

/** What happened again and again, and out of how many times it could have. */
export function repeatText({ kind, subject, who, count, outOf }: Repeat): string {
  const times = `${count} of ${outOf}`
  switch (kind) {
    case 'exception':
      return `${EXCEPTIONS[subject] ?? subject}: ${times} checked invoices to ${who}`
    case 'missing-document':
      return `${DOCUMENTS[subject as keyof typeof DOCUMENTS] ?? subject} missing: ${times} checked cases`
    case 'supplier-late':
      return `${who} delivered late: ${times} orders due so far`
    case 'step-late':
      return `${STEP_NAMES[subject as keyof typeof STEP_NAMES] ?? subject} later than planned: ${times} orders`
    default:
      return `Dispatched after the promised date: ${times} orders due so far`
  }
}

export const LEFT_OUT: Record<Margins['leftOut'][number]['reason'], string> = {
  'not-sent': 'Not dispatched in full yet',
  'no-material-list': 'No material list',
  'no-price': 'A material has no purchase-order price in the same unit',
  'no-invoice-value': 'No invoice with a confirmed taxable value',
}

export const RECORD_PATHS: Record<Repeat['records'][number]['type'], string> = {
  case: '/cases',
  order: '/orders',
  purchase: '/procurement',
}

export const PERIODS: { value: PeriodName; label: string }[] = [
  { value: 'all', label: 'All time' },
  { value: 'this-month', label: 'This month' },
  { value: 'last-month', label: 'Last month' },
  { value: 'last-3-months', label: 'Last 3 months' },
  { value: 'this-year', label: 'This financial year' },
  { value: 'last-year', label: 'Last financial year' },
]

/** A month of the backend (2026-03) as a person writes it. */
export function monthName(month: string, style: 'long' | 'short'): string {
  return new Date(`${month}-01T00:00:00`).toLocaleDateString('en-IN', {
    month: style,
    ...(style === 'long' && { year: 'numeric' }),
  })
}
