import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { useAction } from '../api/useAction'
import { ErrorLine, Field } from './Field'

export interface TypedQuantities {
  day: string
  reference: string | null
  lines: { item: string; quantity: string }[]
}

interface Props<T> {
  label: string
  testId: string
  dayLabel: string
  referenceLabel: string
  verb: string
  saveLabel: string
  items: { item: string; unit: string | null; hint: string }[]
  save: (typed: TypedQuantities) => Promise<T>
  onSaved: (saved: T) => void
  onCancel: () => void
}

/** What arrived or was sent on one day. The person types each quantity; an item left blank did
 *  not move. The figures shown under a field are never filled in for them. */
export function QuantitiesForm<T>(props: Props<T>) {
  const { testId } = props
  const id = useId() // several of these forms can be open on one page
  const { busy, error, run } = useAction()
  const [day, setDay] = useState('')
  const [reference, setReference] = useState('')
  const [quantities, setQuantities] = useState<Record<string, string>>({})
  const lines = Object.entries(quantities)
    .filter(([, quantity]) => quantity.trim())
    .map(([item, quantity]) => ({ item, quantity }))

  async function submit(e: FormEvent) {
    e.preventDefault()
    const saved = await run(() => props.save({ day, reference: reference.trim() || null, lines }))
    if (saved) props.onSaved(saved)
  }

  return (
    <form aria-label={props.label} data-testid={`${testId}-form`} onSubmit={(e) => void submit(e)}>
      <Stack spacing={4} sx={{ maxWidth: 640, mt: 2, mb: 4 }}>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={4}>
          <Field
            label={props.dayLabel}
            type="date"
            id={`${id}-date`}
            testId={`${testId}-date`}
            required
            value={day}
            onChange={(e) => setDay(e.target.value)}
          />
          <Field
            label={props.referenceLabel}
            id={`${id}-reference`}
            testId={`${testId}-reference`}
            value={reference}
            onChange={(e) => setReference(e.target.value)}
          />
        </Stack>
        {props.items.map(({ item, unit, hint }) => (
          <Field
            key={item}
            id={`${id}-quantity-${item}`}
            label={`${item}: quantity ${props.verb}${unit ? ` (${unit})` : ''}`}
            testId={`${testId}-quantity-${item}`}
            helperText={hint}
            value={quantities[item] ?? ''}
            onChange={(e) => setQuantities({ ...quantities, [item]: e.target.value })}
          />
        ))}
        <ErrorLine message={error} />
        <Stack direction="row" spacing={2}>
          <Button
            type="submit"
            variant="contained"
            size="small"
            disabled={busy || !day || lines.length === 0}
            data-testid={`${testId}-save`}
          >
            {busy ? 'Saving…' : props.saveLabel}
          </Button>
          <Button size="small" disabled={busy} onClick={props.onCancel}>
            Cancel
          </Button>
        </Stack>
      </Stack>
    </form>
  )
}
