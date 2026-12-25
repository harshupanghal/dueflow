import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { Fragment, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import type { Milestone, SalesOrder, SectionProps } from './types'
import { STEP_NAMES } from '../../components/orderReasons'
import { SectionHeader } from '../../components/SectionHeader'

/** The promised date and the steps before dispatch, each with the date planned and the date done. */
export function PlanSection({ order, onChanged }: SectionProps) {
  const [editing, setEditing] = useState(false)
  return (
    <section aria-labelledby="plan-title">
      <SectionHeader
        id="plan-title"
        underTab
        hint="The promised date, and the steps before dispatch."
        title="Dates"
        action={
          !editing && (
            <Button variant="outlined" data-testid="plan-edit" onClick={() => setEditing(true)}>
              Change dates
            </Button>
          )
        }
      />
      {editing ? (
        <PlanForm
          order={order}
          onCancel={() => setEditing(false)}
          onChanged={(changed) => {
            setEditing(false)
            onChanged(changed)
          }}
        />
      ) : (
        <Box
          component="dl"
          sx={{
            m: 0,
            display: 'grid',
            gridTemplateColumns: 'max-content 1fr',
            columnGap: 8,
            rowGap: 3,
          }}
        >
          <Typography component="dt" color="textSecondary">
            Promised by
          </Typography>
          <Typography component="dd" sx={{ m: 0 }}>
            {order.dueOn ?? 'not recorded'}
          </Typography>
          {order.milestones.map((m) => (
            <Fragment key={m.kind}>
              <Typography component="dt" color="textSecondary">
                {STEP_NAMES[m.kind]}
              </Typography>
              <Typography component="dd" sx={{ m: 0 }} data-testid={`step-${m.kind}`}>
                {stepText(m)}
              </Typography>
            </Fragment>
          ))}
        </Box>
      )}
    </section>
  )
}

function stepText({ dueOn, doneOn }: Milestone): string {
  if (doneOn) return dueOn ? `done on ${doneOn} (planned ${dueOn})` : `done on ${doneOn}`
  return dueOn ? `planned for ${dueOn}` : 'not planned'
}

function PlanForm({ order, onChanged, onCancel }: SectionProps & { onCancel: () => void }) {
  const { busy, error, run } = useAction()
  const [dueOn, setDueOn] = useState(order.dueOn ?? '')
  const [steps, setSteps] = useState(order.milestones)

  const change = (kind: Milestone['kind'], dates: Partial<Milestone>) =>
    setSteps(steps.map((s) => (s.kind === kind ? { ...s, ...dates } : s)))

  async function save(e: FormEvent) {
    e.preventDefault()
    const body = { dueOn: dueOn || null, milestones: steps }
    const changed = await run(() =>
      api.put<SalesOrder>(`/v1/orders/${order.salesOrderId}/plan`, body),
    )
    if (changed) onChanged(changed)
  }

  return (
    <form aria-label="Change dates" onSubmit={(e) => void save(e)}>
      <Stack spacing={4} sx={{ maxWidth: 640 }}>
        <Field
          label="Promised by"
          type="date"
          testId="plan-due"
          value={dueOn}
          onChange={(e) => setDueOn(e.target.value)}
        />
        {steps.map((s) => (
          <Stack key={s.kind} direction={{ xs: 'column', sm: 'row' }} spacing={4}>
            <Field
              label={`${STEP_NAMES[s.kind]}: planned`}
              type="date"
              testId={`plan-${s.kind}-due`}
              value={s.dueOn ?? ''}
              onChange={(e) => change(s.kind, { dueOn: e.target.value || null })}
            />
            <Field
              label={`${STEP_NAMES[s.kind]}: done`}
              type="date"
              testId={`plan-${s.kind}-done`}
              value={s.doneOn ?? ''}
              onChange={(e) => change(s.kind, { doneOn: e.target.value || null })}
            />
          </Stack>
        ))}
        <ErrorLine message={error} />
        <Stack direction="row" spacing={2}>
          <Button
            type="submit"
            variant="contained"
            size="small"
            disabled={busy}
            data-testid="plan-save"
          >
            {busy ? 'Saving…' : 'Save dates'}
          </Button>
          <Button size="small" disabled={busy} onClick={onCancel}>
            Cancel
          </Button>
        </Stack>
      </Stack>
    </form>
  )
}
