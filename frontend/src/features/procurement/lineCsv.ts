import { csvFile } from '../../api/csvFile'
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

/** The checked rows as the file of lines the server reads. */
export function lineCsv(rows: DraftRow[], fileName: string): File {
  const fields = Object.keys(TITLES) as RowField[]
  return csvFile(
    Object.values(TITLES),
    rows.map((row) => fields.map((field) => row[field].trim())),
    fileName,
  )
}
