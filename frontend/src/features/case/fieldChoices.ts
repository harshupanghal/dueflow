// Which values a person can type in. The backend validates every key and value.
const TOTALS = ['currency', 'taxableTotal', 'taxTotal', 'invoiceTotal']
const PRICED = ['quantity', 'unitPrice', 'lineTotal', 'taxRate', 'taxAmount']

export const FIELD_CHOICES: Record<string, { header: string[]; line: string[] }> = {
  po: { header: ['poReference', 'poDate', 'poValidTill', ...TOTALS], line: PRICED },
  invoice: {
    header: ['poReference', 'invoiceNumber', 'invoiceDate', 'paymentDueDate', ...TOTALS],
    line: PRICED,
  },
  delivery: { header: ['challanNumber', 'deliveryDate'], line: ['deliveredQuantity'] },
  receipt: { header: ['grnNumber', 'receiptDate'], line: ['receivedQuantity'] },
}

export function isDateField(name: string): boolean {
  return /Date$|ValidTill$/.test(name)
}
