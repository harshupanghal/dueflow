import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { memo } from 'react'
import { Field } from '../../components/Field'
import { QuietButton } from '../../components/QuietButton'
import type { DraftRow, RowField } from './lineCsv'

interface Props {
  row: DraftRow
  at: number
  onChange: (at: number, field: RowField, value: string) => void
  onRemove: (at: number) => void
}

const FIELDS: {
  field: RowField
  label: string
  span: number
  phone: number
  required?: boolean
}[] = [
  { field: 'item', label: 'Item code', span: 2, phone: 2, required: true },
  { field: 'description', label: 'Description', span: 4, phone: 4 },
  { field: 'quantity', label: 'Quantity', span: 2, phone: 3, required: true },
  { field: 'unit', label: 'Unit', span: 1, phone: 3 },
  { field: 'unitPrice', label: 'Unit price', span: 2, phone: 3, required: true },
  { field: 'taxRate', label: 'GST %', span: 1, phone: 3 },
]

/** One line as it was read, under the document's own words, so the two can be compared. */
export const DraftLine = memo(function DraftLine({ row, at, onChange, onRemove }: Props) {
  const name = `Row ${at + 2}` // as the server and the comparison number it: titles are row 1
  return (
    <Box
      component="li"
      data-testid="draft-line"
      sx={{ py: 4, borderTop: 1, borderColor: 'divider' }}
    >
      <Box sx={{ display: 'flex', gap: 3, alignItems: 'baseline', mb: 1 }}>
        <Typography variant="body2" sx={{ flexGrow: 1, minWidth: 0, overflowWrap: 'anywhere' }}>
          <Box component="span" sx={{ color: 'text.secondary', mr: 2 }}>
            {name}, page {row.page}
          </Box>
          {row.text}
        </Typography>
        <QuietButton aria-label={`Leave out ${name.toLowerCase()}`} onClick={() => onRemove(at)}>
          Leave out
        </QuietButton>
      </Box>
      {row.check && (
        <Typography variant="body2" sx={{ color: 'warning.main', mb: 1 }}>
          {row.check}
        </Typography>
      )}
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', columnGap: 2 }}>
        {FIELDS.map(({ field, label, span, phone, required }) => (
          <Box key={field} sx={{ gridColumn: { xs: `span ${phone}`, sm: `span ${span}` } }}>
            <Field
              id={`draft-${at}-${field}`}
              testId={`draft-${field}`}
              label={label}
              required={required}
              value={row[field]}
              onChange={(e) => onChange(at, field, e.target.value)}
            />
          </Box>
        ))}
      </Box>
    </Box>
  )
})
