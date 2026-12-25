import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import type { Centre, Signals, SignalsProps } from './types'

const WEEKS: Record<number, string> = {
  5: 'Monday to Friday',
  6: 'Monday to Saturday',
  7: 'every day',
}

interface Props extends Pick<SignalsProps, 'onChanged'> {
  centre: Centre
}

/** How much a work centre works. Until a person says so, DueFlow does not judge its load. */
export function HoursControl({ centre, onChanged }: Props) {
  const [editing, setEditing] = useState(false)
  if (editing)
    return (
      <HoursForm
        centre={centre}
        onCancel={() => setEditing(false)}
        onChanged={(signals) => {
          setEditing(false)
          onChanged(signals)
        }}
      />
    )
  const days = centre.daysPerWeek ?? 0
  return (
    <Stack direction="row" spacing={2} useFlexGap sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
      <Typography variant="body2" color="text.secondary">
        {centre.hoursPerDay
          ? `Works ${centre.hoursPerDay} hours a day, ${WEEKS[days] ?? `${days} days a week`}. Holidays are not known.`
          : 'Nobody has said how many hours it works, so nothing is called short.'}
      </Typography>
      <Button
        size="small"
        aria-label={`Set hours of ${centre.name}`}
        data-testid="hours-edit"
        onClick={() => setEditing(true)}
      >
        {centre.hoursPerDay ? 'Change' : 'Set hours'}
      </Button>
    </Stack>
  )
}

function HoursForm({ centre, onChanged, onCancel }: Props & { onCancel: () => void }) {
  const { busy, error, run } = useAction()
  const [hoursPerDay, setHours] = useState(centre.hoursPerDay ?? '')
  const [days, setDays] = useState(String(centre.daysPerWeek ?? 6))

  async function save(e: FormEvent) {
    e.preventDefault()
    const body = {
      centre: centre.name,
      hoursPerDay: hoursPerDay.trim() || null,
      daysPerWeek: Number(days),
    }
    const saved = await run(() => api.put<Signals>('/v1/signals/hours', body))
    if (saved) onChanged(saved)
  }

  return (
    <form aria-label={`Hours of ${centre.name}`} onSubmit={(e) => void save(e)}>
      <Stack spacing={2} sx={{ maxWidth: 560, my: 2 }}>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
          <Field
            label="Hours a day, all machines together"
            testId="hours-per-day"
            inputMode="decimal"
            value={hoursPerDay}
            helperText="Leave empty when you do not know."
            onChange={(e) => setHours(e.target.value)}
          />
          <Field
            select
            label="Days worked"
            testId="hours-days"
            value={days}
            onChange={(e) => setDays(e.target.value)}
          >
            {Object.entries(WEEKS).map(([count, name]) => (
              <option key={count} value={count}>
                {name[0].toUpperCase() + name.slice(1)}
              </option>
            ))}
          </Field>
        </Stack>
        <ErrorLine message={error} />
        <Stack direction="row" spacing={2}>
          <Button
            type="submit"
            size="small"
            variant="contained"
            disabled={busy}
            data-testid="hours-save"
          >
            {busy ? 'Saving…' : 'Save hours'}
          </Button>
          <Button size="small" disabled={busy} onClick={onCancel}>
            Cancel
          </Button>
        </Stack>
      </Stack>
    </form>
  )
}
