import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { CaseAdjustment } from '../../api/types'
import { money } from '../../components/money'
import { QuietButton } from '../../components/QuietButton'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { AdjustmentForm } from './AdjustmentForm'
import { ADJUSTMENT_LABELS } from './paymentLabels'

interface Props {
  caseId: string
  adjustments: CaseAdjustment[]
  onChanged: () => void
}

/** Credit notes, TDS and buyer deductions on this case: why the bank received less than the
 *  invoice total. Removing one asks first, because it raises what is still due. */
export function AdjustmentsSection({ caseId, adjustments, onChanged }: Props) {
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<CaseAdjustment | null>(null)

  return (
    <Box component="section" aria-labelledby="adjustments-heading" sx={{ mt: 7 }}>
      <Typography id="adjustments-heading" variant="subtitle1" component="h3">
        Credit notes and deductions
      </Typography>
      {adjustments.length === 0 ? (
        <Typography variant="body2" color="textSecondary" data-testid="adjustments-empty">
          None recorded. Add one if the buyer paid less because of a credit note, TDS or an agreed
          deduction.
        </Typography>
      ) : (
        <TableContainer sx={{ mt: 2, overflowX: 'auto' }}>
          <Table size="small" data-testid="adjustments-table">
            <TableHead>
              <TableRow>
                <TableCell>Date</TableCell>
                <TableCell>Type</TableCell>
                <TableCell align="right">Amount</TableCell>
                <TableCell>Reference</TableCell>
                <TableCell>Note</TableCell>
                <TableCell aria-label="Actions" />
              </TableRow>
            </TableHead>
            <TableBody>
              {adjustments.map((a) => (
                <TableRow key={a.adjustmentId} data-testid="adjustment-row">
                  <TableCell sx={{ whiteSpace: 'nowrap' }}>{a.date}</TableCell>
                  <TableCell>{ADJUSTMENT_LABELS[a.kind]}</TableCell>
                  <TableCell align="right">{money(a.amount)}</TableCell>
                  <TableCell sx={{ overflowWrap: 'anywhere' }}>{a.reference ?? '—'}</TableCell>
                  <TableCell sx={{ overflowWrap: 'anywhere' }}>{a.note ?? '—'}</TableCell>
                  <TableCell align="right">
                    <QuietButton
                      aria-label={`Remove ${ADJUSTMENT_LABELS[a.kind]} of ${a.amount}`}
                      onClick={() => setRemoving(a)}
                    >
                      Remove
                    </QuietButton>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      {adding ? (
        <AdjustmentForm caseId={caseId} onSaved={onChanged} onCancel={() => setAdding(false)} />
      ) : (
        <Button
          size="small"
          variant="outlined"
          sx={{ mt: 3 }}
          onClick={() => setAdding(true)}
          data-testid="adjustment-add"
        >
          Add credit note or deduction
        </Button>
      )}
      <ConfirmDialog
        open={removing !== null}
        title="Remove this entry?"
        effect={
          removing
            ? `${ADJUSTMENT_LABELS[removing.kind]} of ${removing.amount} will no longer reduce what is due. The case history keeps a record of it.`
            : ''
        }
        confirmLabel="Remove"
        onConfirm={async () => {
          await api.del(`/v1/cases/${caseId}/adjustments/${removing?.adjustmentId}`)
          onChanged()
        }}
        onClose={() => setRemoving(null)}
      />
    </Box>
  )
}
