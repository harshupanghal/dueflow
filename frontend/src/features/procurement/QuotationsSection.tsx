import Button from '@mui/material/Button'
import { useState } from 'react'
import { api } from '../../api/client'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { EmptyState } from '../../components/EmptyState'
import { ComparisonTable } from './ComparisonTable'
import { QuotationForm } from './QuotationForm'
import type { Purchase, Quotation } from './types'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'

interface Props {
  purchase: Purchase
  onChanged: (purchase: Purchase) => void
}

export function QuotationsSection({ purchase, onChanged }: Props) {
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<Quotation | null>(null)
  return (
    <section aria-labelledby="quotations-title">
      <SectionHeader
        id="quotations-title"
        title="Quotations"
        action={
          <Button variant="outlined" data-testid="quotation-add" onClick={() => setAdding(true)}>
            Add a quotation
          </Button>
        }
      />
      <SidePanel roomy open={adding} title="Add a quotation" onClose={() => setAdding(false)}>
        <QuotationForm
          purchaseId={purchase.purchaseId}
          onCancel={() => setAdding(false)}
          onSaved={(changed) => {
            setAdding(false)
            onChanged(changed)
          }}
        />
      </SidePanel>
      {purchase.quotations.length > 0 && (
        <ComparisonTable purchase={purchase} onRemove={setRemoving} />
      )}
      {purchase.quotations.length === 0 && (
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
