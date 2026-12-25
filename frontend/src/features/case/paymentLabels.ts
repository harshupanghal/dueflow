import type { CaseAdjustment, CasePayments } from '../../api/types'
import { money } from '../../components/money'

export const ADJUSTMENT_LABELS: Record<CaseAdjustment['kind'], string> = {
  'credit-note': 'Credit note',
  tds: 'TDS',
  'buyer-deduction': 'Buyer deduction',
}

/** The outstanding line in words: what is still due, or by how much it was overpaid. */
export function outstandingText(p: CasePayments): string | null {
  if (p.outstanding === null) return null
  if (p.status === 'overpaid') return `Overpaid by ${money(p.outstanding.replace(/^-/, ''))}`
  return `Outstanding ${money(p.outstanding)}`
}
