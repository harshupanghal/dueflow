import Button from '@mui/material/Button'
import Link from '@mui/material/Link'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Field } from '../../components/Field'

interface Props {
  onChosen: (query: string) => void
  query: string
}

/** Invoice dates to look at, and the pack of the same period. Empty dates mean all invoices. */
export function PeriodForm({ onChosen, query }: Props) {
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')

  function show(e: FormEvent) {
    e.preventDefault()
    const given = Object.entries({ from, to }).filter(([, day]) => day)
    onChosen(given.length ? `?${new URLSearchParams(given)}` : '')
  }

  return (
    <form aria-label="Invoice period" onSubmit={show}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={2}
        useFlexGap
        sx={{ alignItems: { sm: 'flex-end' }, flexWrap: 'wrap', mb: 6 }}
      >
        <Field
          label="Invoices dated from"
          type="date"
          testId="period-from"
          sx={{ maxWidth: { sm: 190 } }}
          value={from}
          onChange={(e) => setFrom(e.target.value)}
        />
        <Field
          label="To"
          type="date"
          testId="period-to"
          sx={{ maxWidth: { sm: 190 } }}
          value={to}
          onChange={(e) => setTo(e.target.value)}
        />
        <Button type="submit" variant="outlined" data-testid="period-show">
          Show
        </Button>
        <Link
          href={`/v1/compliance/pack${query}`}
          download
          data-testid="pack-download"
          sx={{ ml: { sm: 'auto' } }}
        >
          Download exception pack
        </Link>
      </Stack>
    </form>
  )
}
