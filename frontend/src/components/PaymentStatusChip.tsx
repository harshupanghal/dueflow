import type { ChipKind } from '../theme/tokens'
import { StatusChip } from './StatusChip'

export type PaymentStatus =
  'unpaid' | 'part-paid' | 'paid' | 'settled' | 'overpaid' | 'total-unknown'

/** How each payment status reads, with an icon kind so it never depends on colour alone. Shared by
 *  the case's Payments tab and the receivables list. */
export const PAYMENT_STATUS: Record<PaymentStatus, { kind: ChipKind; label: string }> = {
  unpaid: { kind: 'neutral', label: 'Not paid yet' },
  'part-paid': { kind: 'warning', label: 'Part paid' },
  paid: { kind: 'success', label: 'Paid' },
  settled: { kind: 'success', label: 'Settled with deductions' },
  overpaid: { kind: 'info', label: 'Overpaid' },
  'total-unknown': { kind: 'neutral', label: 'Invoice total not confirmed' },
}

export function PaymentStatusChip({ status }: { status: PaymentStatus }) {
  const { kind, label } = PAYMENT_STATUS[status]
  return <StatusChip kind={kind} label={label} />
}
