import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { EmptyState } from '../../components/EmptyState'
import { ComparisonTable } from './ComparisonTable'
import { QuotationForm } from './QuotationForm'
import type { Purchase, Quotation } from './types'

interface Props {
  purchase: Purchase
  onChanged: (purchase: Purchase) => void
}

export function QuotationsSection({ purchase, onChanged }: Props) {
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<Quotation | null>(null)
  return (
    <section aria-labelledby="quotations-title">
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center', mb: 3 }}>
        <Typography id="quotations-title" variant="h6" component="h2" sx={{ flexGrow: 1 }}>
          Quotations
        </Typography>
        {!adding && (
          <Button variant="outlined" data-testid="quotation-add" onClick={() => setAdding(true)}>
            Add a quotation
          </Button>
        )}
      </Stack>
      {adding && (
        <QuotationForm
          purchaseId={purchase.purchaseId}
          onCancel={() => setAdding(false)}
          onSaved={(changed) => {
            setAdding(false)
            onChanged(changed)
          }}
        />
      )}
      {purchase.quotations.length > 0 && (
        <ComparisonTable purchase={purchase} onRemove={setRemoving} />
      )}
      {purchase.quotations.length === 0 && !adding && (
        <EmptyState
          icon="file"
          title="No quotations yet."
          hint="Add one for each supplier. Two or more are compared item by item."
          testId="quotations-empty"
        />
      )}
      <ConfirmDialog
        open={removing !== null}
        title="Remove this quotation?"
        effect={`${removing?.vendorName ?? ''} ${removing?.reference ?? ''} will no longer be compared. You can add a corrected file afterwards.`}
        confirmLabel="Remove quotation"
        onConfirm={async () => {
          if (!removing) return
          onChanged(await api.del<Purchase>(`/v1/procurement/quotations/${removing.quotationId}`))
        }}
        onClose={() => setRemoving(null)}
      />
    </section>
  )
}
