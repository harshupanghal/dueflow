import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import type { Buyer, CaseSummary } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'

export function NewCaseForm({ buyers }: { buyers: Buyer[] }) {
  const navigate = useNavigate()
  const { busy, error, run } = useAction()
  const [buyerId, setBuyerId] = useState('')
  const [poReference, setPoReference] = useState('')
  const [invoiceNumber, setInvoiceNumber] = useState('')

  async function submit(e: FormEvent) {
    e.preventDefault()
    const created = await run(() =>
      api.post<CaseSummary>('/v1/cases', {
        buyerId,
        poReference,
        ...(invoiceNumber.trim() ? { invoiceNumber } : {}),
      }),
    )
    if (created) navigate(`/cases/${created.caseId}`)
  }

  return (
    <form onSubmit={(e) => void submit(e)} data-testid="new-case-form">
      <Typography variant="h6" component="h2">
        New case
      </Typography>
      <Field
        select
        label="Buyer"
        testId="case-buyer"
        value={buyerId}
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
        testId="case-po"
        value={poReference}
        onChange={(e) => setPoReference(e.target.value)}
      />
      <Field
        label="Invoice number (optional)"
        testId="case-invoice"
        value={invoiceNumber}
        onChange={(e) => setInvoiceNumber(e.target.value)}
      />
      <ErrorLine message={error} />
      <Button
        type="submit"
        variant="contained"
        data-testid="case-submit"
        fullWidth
        sx={{ mt: 3 }}
        disabled={busy || buyerId === '' || poReference.trim() === ''}
      >
        Create case
      </Button>
    </form>
  )
}
