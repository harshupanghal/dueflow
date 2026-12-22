import type { CasePayments } from '../../api/types'

/** The outstanding line in words: what is still due, or by how much it was overpaid. */
export function outstandingText(p: CasePayments): string | null {
  if (p.outstanding === null) return null
  if (p.status === 'overpaid') return `Overpaid by ${p.outstanding.replace(/^-/, '')}`
  return `Outstanding ${p.outstanding}`
}
