import type { components } from '../api/schema'
import type { ChipKind } from '../theme/tokens'

type Schemas = components['schemas']
type DocumentType = Schemas['CasesView']['requiredDocuments'][number]
type Standing = Pick<Schemas['RecordView'], 'status' | 'days' | 'on'>

export const DOCUMENTS: Record<DocumentType, string> = {
  po: 'Purchase order',
  invoice: 'Invoice',
  'delivery-evidence': 'Delivery proof',
  'buyer-receipt': 'Buyer’s goods receipt',
}

const inDays = (days: number) =>
  days === 0 ? 'today' : days === 1 ? 'tomorrow' : `in ${days} days`

const daysAgo = (days: number) => (days === 1 ? 'yesterday' : `${days} days ago`)

/** What the backend found, in a few words. */
export function standingLabel({ status, days, on }: Standing): {
  kind: ChipKind
  label: string
} {
  switch (status) {
    case 'missing':
      return { kind: 'danger', label: 'No copy' }
    case 'expired':
      return { kind: 'danger', label: `Expired ${daysAgo(-(days ?? 0))}` }
    case 'not-started':
      return { kind: 'warning', label: `Valid only from ${on}` }
    case 'unknown':
      return { kind: 'warning', label: 'End date not recorded' }
    case 'expiring':
      return { kind: 'warning', label: `Ends ${inDays(days ?? 0)}` }
    default:
      return { kind: 'success', label: on ? `Valid until ${on}` : 'Valid, no end date' }
  }
}
