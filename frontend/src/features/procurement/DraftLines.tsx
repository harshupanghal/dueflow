import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { count } from '../../components/count'
import { money } from '../../components/money'
import { DraftLine } from './DraftLine'
import type { DraftRow, RowField } from './lineCsv'
import type { LineDraft } from './types'

interface Props {
  draft: LineDraft
  rows: DraftRow[]
  onChange: (at: number, field: RowField, value: string) => void
  onRemove: (at: number) => void
}

/** What was read of a PDF or scan. Nothing of it counts until the person adds it. */
export function DraftLines({ draft, rows, onChange, onRemove }: Props) {
  const { scannedPages, emptyPages, notRead } = draft
  return (
    <section aria-labelledby="draft-title" data-testid="line-draft">
      <Typography id="draft-title" variant="subtitle1" component="h3">
        {count(draft.lines.length, 'line')} read from {draft.fileName}
      </Typography>
      <Typography variant="body2" color="textSecondary" sx={{ mb: 3 }}>
        Compare each line with the document and correct it here.
        {draft.goods && ` As read, they come to ${money(draft.goods)} before tax.`} Use the item
        code you compare suppliers by.
      </Typography>
      {scannedPages.length > 0 && (
        <Alert severity="warning" sx={{ mb: 3 }}>
          This is a scan, where a digit can be misread. Check every figure.
        </Alert>
      )}
      {emptyPages.length > 0 && (
        <Typography variant="body2" sx={{ mb: 3 }}>
          No lines were found on page {emptyPages.join(', ')}.
        </Typography>
      )}
      {notRead.length > 0 && (
        <Box sx={{ mb: 3 }} data-testid="draft-not-read">
          <Typography variant="body2">Also in the table, but not read as items:</Typography>
          <Box component="ul" sx={{ m: 0, pl: 5, typography: 'body2', color: 'text.secondary' }}>
            {notRead.map((line, i) => (
              <li key={i}>{line.text}</li>
            ))}
          </Box>
        </Box>
      )}
      <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
        {rows.map((row, at) => (
          <DraftLine key={at} row={row} at={at} onChange={onChange} onRemove={onRemove} />
        ))}
      </Box>
    </section>
  )
}
