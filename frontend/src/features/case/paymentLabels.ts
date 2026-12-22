import type { ChipKind } from '../../theme/tokens'
import type { CasePayments } from '../../api/types'

type Status = CasePayments['status']

/** How each payment status reads, with an icon kind so it never depends on colour alone. */
export const PAYMENT_STATUS: Record<Status, { kind: ChipKind; label: string }> = {
  unpaid: { kind: 'neutral', label: 'Not paid yet' },
  'part-paid': { kind: 'warning', label: 'Part paid' },
  paid: { kind: 'success', label: 'Paid' },
  overpaid: { kind: 'info', label: 'Overpaid' },
  'total-unknown': { kind: 'neutral', label: 'Invoice total not confirmed' },
}

/** The outstanding line in words: what is still due, or by how much it was overpaid. */
export function outstandingText(p: CasePayments): string | null {
  if (p.outstanding === null) return null
  if (p.status === 'overpaid') return `Overpaid by ${p.outstanding.replace(/^-/, '')}`
  return `Outstanding ${p.outstanding}`
}
