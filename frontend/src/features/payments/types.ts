export interface PaymentStatementCounts {
  matched: number
  'amount-mismatch': number
  unmatched: number
  ambiguous: number
}

export interface PaymentStatement {
  statementId: string
  originalName: string
  rowCount: number
  uploadedAt: string
  counts: PaymentStatementCounts
}

export type PaymentMatchStatus = 'matched' | 'amount-mismatch' | 'unmatched' | 'ambiguous'

export interface PaymentMatch {
  status: PaymentMatchStatus
  caseId: string | null
  comparedValues: Record<string, string>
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
  transactions: PaymentTransaction[]
}

export interface PaymentStatementResult {
  statementId: string
  rowCount: number
  counts: PaymentStatementCounts
}
