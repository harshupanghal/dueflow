import type { LineDraft } from './types'

export type DraftRow = LineDraft['lines'][number]
export type RowField = 'item' | 'description' | 'quantity' | 'unit' | 'unitPrice' | 'taxRate'

const TITLES: Record<RowField, string> = {
  item: 'item',
  description: 'description',
  quantity: 'quantity',
  unit: 'unit',
  unitPrice: 'unit price',
  taxRate: 'gst',
}

const quoted = (text: string) => `"${text.replaceAll('"', '""')}"`

/** The checked rows as the file of lines the server reads and checks like any other. */
export function lineCsv(rows: DraftRow[], fileName: string): File {
  const fields = Object.keys(TITLES) as RowField[]
  const lines = [
    Object.values(TITLES).join(','),
    ...rows.map((row) => fields.map((field) => quoted(row[field].trim())).join(',')),
  ]
  return new File([lines.join('\n')], fileName, { type: 'text/csv' })
}
