// Display wording only. The backend decides what each field and rule means.
const DOCUMENTS: Record<string, string> = {
  po: 'PO',
  invoice: 'Invoice',
  delivery: 'Delivery',
  receipt: 'Receipt',
  email: 'Buyer email',
}

const FIELDS: Record<string, string> = {
  'delivery-challan': 'delivery challan',
  poReference: 'PO reference',
  invoiceNumber: 'invoice number',
  invoiceDate: 'invoice date',
  poDate: 'PO date',
  poValidTill: 'valid till',
  paymentDueDate: 'payment due date',
  unitPrice: 'unit price',
  lineTotal: 'line total',
  taxRate: 'tax rate %',
  taxAmount: 'tax amount',
  taxableTotal: 'taxable total',
  taxTotal: 'tax total',
  invoiceTotal: 'grand total',
  deliveredQuantity: 'delivered quantity',
  receivedQuantity: 'received quantity',
  challanNumber: 'challan number',
  deliveryDate: 'delivery date',
  grnNumber: 'GRN number',
  receiptDate: 'receipt date',
  paymentClaim: 'payment claim',
}

export function documentLabel(role: string): string {
  return DOCUMENTS[role] ?? role
}

export function labelFor(fieldKey: string): string {
  const [role, ...rest] = fieldKey.split('.')
  return [documentLabel(role), ...rest.map((part) => FIELDS[part] ?? part)].join(' ')
}

/** The name of a field shown under its document's own heading. */
export function fieldLabel(fieldKey: string): string {
  const name = fieldKey
    .split('.')
    .slice(1)
    .map((part) => FIELDS[part] ?? part)
    .join(' ')
  return name.charAt(0).toUpperCase() + name.slice(1)
}

const RULES: Record<string, string> = {
  PO_INVOICE_REFERENCE: 'PO reference matches',
  DATE_PO_VALIDITY: 'Invoice dated within PO validity',
  PO_INVOICE_QUANTITY: 'Quantity matches PO',
  PO_INVOICE_UNIT_PRICE: 'Unit price matches PO',
  PO_INVOICE_LINE_TOTAL: 'Line total matches PO',
  PO_INVOICE_TOTAL: 'Grand total matches PO',
  INVOICE_LINE_ARITHMETIC: 'Line arithmetic is right',
  INVOICE_TOTAL_ARITHMETIC: 'Invoice totals add up',
  INVOICE_DELIVERY_QUANTITY: 'Quantity matches delivery',
  INVOICE_RECEIPT_QUANTITY: 'Quantity matches goods receipt',
  REVIEW_PARTIAL_DELIVERY: 'Partial delivery',
  REVIEW_PARTIAL_PAYMENT: 'Part payment reported',
}

export function ruleLabel(ruleId: string): string {
  return RULES[ruleId] ?? ruleId
}

const VERBS: Record<string, string> = {
  confirm: 'confirmed',
  correct: 'corrected',
  enter: 'entered',
}
const FIELD_CHANGE = /^((?:po|invoice|delivery|receipt|email)\.\S+) (confirm|correct|enter)$/
const RECORD_ID = / [0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/

/** A recorded timeline summary in plain words: field keys named, internal record ids left out. */
export function summaryLabel(summary: string): string {
  const change = FIELD_CHANGE.exec(summary)
  if (change) return `${labelFor(change[1])} ${VERBS[change[2]]}`
  return summary.replace(RECORD_ID, '').replace(/^Check run$/, 'Checks run')
}

export function fileSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const REFUSALS: Record<string, string> = {
  duplicate: 'this file is already in the case',
  unsupported: 'this file type is not accepted here',
  empty: 'the file is empty',
  too_large: 'the file is larger than 10 MB',
  password_protected: 'the file is protected by a password', // pragma: allowlist secret
  corrupted: 'the file cannot be opened',
  not_stored: 'it could not be saved, try again',
  too_many_files: 'the case has as many files as it can hold',
}

export function refusalText(reason?: string | null): string {
  return REFUSALS[reason ?? ''] ?? reason ?? 'refused'
}
