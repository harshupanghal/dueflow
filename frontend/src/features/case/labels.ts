// Display wording only. The backend decides what each field and rule means.
const DOCUMENTS: Record<string, string> = {
  po: 'PO',
  invoice: 'Invoice',
  delivery: 'Delivery',
  receipt: 'Receipt',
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
}

export function documentLabel(role: string): string {
  return DOCUMENTS[role] ?? role
}

export function labelFor(fieldKey: string): string {
  const [role, ...rest] = fieldKey.split('.')
  return [documentLabel(role), ...rest.map((part) => FIELDS[part] ?? part)].join(' ')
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
}

export function ruleLabel(ruleId: string): string {
  return RULES[ruleId] ?? ruleId
}
