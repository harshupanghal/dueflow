import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import { useAction } from '../../api/useAction'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { ErrorLine } from '../../components/Field'
import { SidePanel } from '../../components/SidePanel'

type Reading = components['schemas']['EInvoiceReading']
type Check = Reading['checks'][number]
type Code = NonNullable<Reading['code']>

const LABELS: Record<Check['key'], string> = {
  'invoice-number': 'Invoice number',
  'invoice-date': 'Invoice date',
  'invoice-total': 'Total',
  'buyer-gst-number': "Buyer's GST number",
}

const SIGNATURE: Record<Code['signature'], ['success' | 'error' | 'warning', string]> = {
  valid: ['success', 'The government signed this code. It has not been changed since.'],
  broken: ['error', 'This code is not genuine. It was changed after it was signed, or made up.'],
  'unknown-key': [
    'warning',
    'DueFlow does not have the key this code was signed with, so it cannot say if it is genuine.',
  ],
}

const KINDS = { invoice: 'Invoice', 'credit-note': 'Credit note', 'debit-note': 'Debit note' }

function verdict({ same, inCase }: Check) {
  if (same === null) return inCase === null ? 'Not in the case yet' : 'Not on the code'
  return same ? 'Same' : 'Different'
}

interface Props {
  documentId: string
  buyerId: string
}

function Result({ documentId, buyerId }: Props) {
  const { state, data, error, reload } = useResource(
    () => api.get<Reading>(`/v1/documents/${documentId}/e-invoice`),
    [documentId],
  )
  const saving = useAction()
  const code = data?.code
  const buyerGst = data?.checks.find((c) => c.key === 'buyer-gst-number')

  async function saveNumber() {
    const saved = await saving.run(() =>
      api.put(`/v1/gst-numbers/buyer/${buyerId}`, { gstNumber: buyerGst?.onCode }),
    )
    if (saved) reload()
  }

  return (
    <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
      {data && !code && (
        <Typography data-testid="no-einvoice">
          This PDF has no signed e-invoice code on its first pages. Not every business has to print
          one.
        </Typography>
      )}
      {data && code && (
        <Stack spacing={5}>
          <Alert severity={SIGNATURE[code.signature][0]} data-testid="einvoice-signature">
            {SIGNATURE[code.signature][1]}
          </Alert>
          <Table size="small" aria-label="The code beside the case">
            <TableHead>
              <TableRow>
                <TableCell>What</TableCell>
                <TableCell>On the code</TableCell>
                <TableCell>In the case</TableCell>
                <TableCell>Result</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {data.checks.map((c) => (
                <TableRow key={c.key} data-testid={`einvoice-${c.key}`}>
                  <TableCell>{LABELS[c.key]}</TableCell>
                  <TableCell>{c.onCode || 'Not stated'}</TableCell>
                  <TableCell>{c.inCase ?? 'Not known'}</TableCell>
                  <TableCell sx={{ color: c.same === false ? 'error.main' : undefined }}>
                    {verdict(c)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          {code.signature === 'valid' && buyerGst?.onCode && buyerGst.inCase === null && (
            <Button
              variant="outlined"
              sx={{ alignSelf: 'flex-start' }}
              disabled={saving.busy}
              onClick={() => void saveNumber()}
            >
              Save this GST number for the buyer
            </Button>
          )}
          <ErrorLine message={saving.error} />
          <Typography variant="body2" color="textSecondary" sx={{ overflowWrap: 'anywhere' }}>
            {code.kind ? KINDS[code.kind] : 'Document'} from {code.sellerGstNumber ?? 'a seller'}.
            Reference number {code.irn}. The total of the case counts once a person confirmed it.
          </Typography>
        </Stack>
      )}
    </DataRegion>
  )
}

/** The QR code the government signs on an e-invoice, read from the PDF and set beside the case. */
export function EInvoice(props: Props) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button size="small" data-testid="einvoice-open" onClick={() => setOpen(true)}>
        Check e-invoice code
      </Button>
      <SidePanel roomy open={open} title="E-invoice code" onClose={() => setOpen(false)}>
        <Result {...props} />
      </SidePanel>
    </>
  )
}
