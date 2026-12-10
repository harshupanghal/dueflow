import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

export interface Line {
  lineRef: string
  description: string
}

export interface Match {
  poLineRef: string
  invoiceLineRef: string | null
  deliveryLineRef: string | null
  status: 'confirmed' | 'no-match'
  matchVersion: number
}

interface Props {
  line: Line
  invoiceLines: Line[]
  deliveryLines: Line[]
  match: Match | undefined
  canEdit: boolean
  busy: boolean
  onSave: (body: Record<string, unknown>) => void
}

const same = (lines: Line[], ref: string) => (lines.some((l) => l.lineRef === ref) ? ref : '')

function summary(match: Match | undefined): string {
  if (!match) return 'Not decided'
  if (match.status === 'no-match') return 'Marked as not on the invoice'
  const delivery = match.deliveryLineRef ? `, delivery line ${match.deliveryLineRef}` : ''
  return `Matched to invoice line ${match.invoiceLineRef}${delivery}`
}

export function MatchRow({
  line,
  invoiceLines,
  deliveryLines,
  match,
  canEdit,
  busy,
  onSave,
}: Props) {
  const [invoice, setInvoice] = useState(match?.invoiceLineRef ?? same(invoiceLines, line.lineRef))
  const [delivery, setDelivery] = useState(
    match?.deliveryLineRef ?? same(deliveryLines, line.lineRef),
  )
  const base = { poLineRef: line.lineRef, matchVersion: match?.matchVersion ?? 0 }

  const picker = (
    label: string,
    value: string,
    set: (v: string) => void,
    lines: Line[],
    testId: string,
  ) => (
    <TextField
      select
      label={label}
      value={value}
      onChange={(e) => set(e.target.value)}
      size="small"
      disabled={!canEdit}
      slotProps={{
        select: { native: true },
        inputLabel: { shrink: true },
        htmlInput: { 'data-testid': testId },
      }}
      sx={{ minWidth: 200, flex: 1 }}
    >
      <option value="">None</option>
      {lines.map((l) => (
        <option key={l.lineRef} value={l.lineRef}>
          {l.lineRef}
          {l.description && ` (${l.description})`}
        </option>
      ))}
    </TextField>
  )

  return (
    <Box component="li" sx={{ py: 4, borderTop: 1, borderColor: 'divider' }}>
      <Typography sx={{ fontWeight: 600 }}>
        PO line {line.lineRef}
        {line.description && `: ${line.description}`}
      </Typography>
      <Typography variant="body2" color="text.secondary" data-testid={`match-${line.lineRef}`}>
        {summary(match)}
      </Typography>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 3, mt: 3, alignItems: 'center' }}>
        {picker('Invoice line', invoice, setInvoice, invoiceLines, `match-invoice-${line.lineRef}`)}
        {deliveryLines.length > 0 &&
          picker(
            'Delivery line',
            delivery,
            setDelivery,
            deliveryLines,
            `match-delivery-${line.lineRef}`,
          )}
        {canEdit && (
          <>
            <Button
              variant="outlined"
              disabled={busy || !invoice}
              onClick={() =>
                onSave({
                  ...base,
                  status: 'confirmed',
                  invoiceLineRef: invoice,
                  deliveryLineRef: delivery || null,
                })
              }
            >
              Confirm match
            </Button>
            <Button disabled={busy} onClick={() => onSave({ ...base, status: 'no-match' })}>
              Not on the invoice
            </Button>
          </>
        )}
      </Box>
    </Box>
  )
}
