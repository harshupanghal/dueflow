export interface PaymentStatementCounts {
  matched: number
  'amount-mismatch': number
  unmatched: number
  ambiguous: number
  split: number
}

export interface PaymentStatement {
  statementId: string
  originalName: string
  rowCount: number
  uploadedAt: string
  counts: PaymentStatementCounts
}

export type PaymentMatchStatus = 'matched' | 'amount-mismatch' | 'unmatched' | 'ambiguous' | 'split'

/** One case's part of a split receipt. */
export interface PaymentShare {
  caseId: string
  caseNumber: string
  amount: string
}

export type SplitPart = Pick<PaymentShare, 'caseId' | 'amount'>

export interface PaymentMatch {
  status: PaymentMatchStatus
  caseId: string | null
  comparedValues: Record<string, string>
  allocations?: PaymentShare[]
  unallocated?: string | null
  resolvedBy: string | null
  resolvedAt: string | null
}

export const MATCH_CHIP_KIND: Record<
  PaymentMatchStatus,
  'success' | 'warning' | 'neutral' | 'info'
> = {
  matched: 'success',
  'amount-mismatch': 'warning',
  unmatched: 'neutral',
  ambiguous: 'info',
  split: 'success',
}

export const MATCH_LABELS: Record<PaymentMatchStatus, string> = {
  matched: 'Matched',
  'amount-mismatch': 'Amount differs',
  unmatched: 'No case yet',
  ambiguous: 'Several cases fit',
  split: 'Split',
}

export interface PaymentTransaction {
  transactionId: string
  lineRef: string
  date: string
  amount: string
  direction: 'credit' | 'debit'
  reference: string | null
  match: PaymentMatch
}

export interface PaymentStatementDetail extends PaymentStatement {
  /** Credits that would be matched differently with the invoices as they are now. */
  outdated?: number
  transactions: PaymentTransaction[]
}

export interface PaymentStatementResult {
  statementId: string
  rowCount: number
  counts: PaymentStatementCounts
}
