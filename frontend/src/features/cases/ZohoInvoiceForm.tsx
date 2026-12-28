import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import type { Buyer } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import type { OutsideInvoice } from './ZohoInvoices'

interface Props {
  invoice: OutsideInvoice
  buyers: Buyer[]
  onCreated: (caseId: string) => void
}

/** What a case needs besides the invoice: which buyer it is, and the buyer's order number. */
export function ZohoInvoiceForm({ invoice, buyers, onCreated }: Props) {
  const { busy, error, run } = useAction()
  const [buyerId, setBuyerId] = useState(invoice.buyerId ?? '')
  const [poReference, setPoReference] = useState(invoice.poReference)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const path = `/v1/connections/zoho/invoices/${invoice.invoiceId}/case`
    const created = await run(() => api.post<{ caseId: string }>(path, { buyerId, poReference }))
    if (created) onCreated(created.caseId)
  }

  return (
    <form onSubmit={(e) => void submit(e)} data-testid="zoho-invoice-form">
      <Typography variant="subtitle1" component="h3">
        Invoice {invoice.invoiceNumber}
      </Typography>
      <Typography variant="body2" color="textSecondary" sx={{ mb: 4 }}>
        A new case is made with this invoice’s PDF in it. You confirm its values there, as always.
      </Typography>
      <Field
        select
        label="Buyer"
        testId="zoho-invoice-buyer"
        value={buyerId}
        helperText={
          invoice.buyerId ? undefined : `Zoho Books calls this customer ${invoice.party}.`
        }
        onChange={(e) => setBuyerId(e.target.value)}
      >
        <option value="">Choose a buyer</option>
        {buyers.map((b) => (
          <option key={b.buyerId} value={b.buyerId}>
            {b.name}
          </option>
        ))}
      </Field>
      <Field
        label="PO reference"
        testId="zoho-invoice-po"
        value={poReference}
        onChange={(e) => setPoReference(e.target.value)}
      />
      <ErrorLine message={error} />
      <Button
        type="submit"
        variant="contained"
        data-testid="zoho-invoice-submit"
        sx={{ mt: 5 }}
        disabled={busy || buyerId === '' || poReference.trim() === ''}
      >
        {busy ? 'Creating…' : 'Create case'}
      </Button>
    </form>
  )
}
