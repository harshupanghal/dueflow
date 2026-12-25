import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import type { PurchaseSummary } from './types'

export function NewPurchaseForm({ onCreated }: { onCreated: (purchaseId: string) => void }) {
  const { busy, error, run } = useAction()
  const [title, setTitle] = useState('')

  async function create(e: FormEvent) {
    e.preventDefault()
    const made = await run(() => api.post<PurchaseSummary>('/v1/procurement/purchases', { title }))
    if (made) onCreated(made.purchaseId)
  }

  return (
    <form aria-label="Start a purchase" onSubmit={(e) => void create(e)}>
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
        <Field
          label="What are you buying?"
          testId="purchase-title"
          placeholder="For example: Steel rods for March"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <Button
          type="submit"
          variant="contained"
          sx={{ flexShrink: 0 }}
          disabled={busy || !title.trim()}
          data-testid="purchase-create"
        >
          {busy ? 'Starting…' : 'Compare quotations'}
        </Button>
      </Stack>
      <ErrorLine message={error} />
    </form>
  )
}
