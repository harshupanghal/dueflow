import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import type { Buyer, CaseSummary } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'

interface Props {
  buyers: Buyer[]
  /** Called when the person leaves the form for the buyers list. */
  onLeave: () => void
}

export function NewCaseForm({ buyers, onLeave }: Props) {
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

  if (buyers.length === 0)
    return (
      <Typography data-testid="case-no-buyers">
        A case belongs to a buyer.{' '}
        <Link to="/cases?part=buyers" onClick={onLeave}>
          Add the buyer first
        </Link>
        .
      </Typography>
    )
  return (
    <form onSubmit={(e) => void submit(e)} data-testid="new-case-form">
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
        sx={{ mt: 5 }}
        disabled={busy || buyerId === '' || poReference.trim() === ''}
      >
        Create case
      </Button>
    </form>
  )
}
