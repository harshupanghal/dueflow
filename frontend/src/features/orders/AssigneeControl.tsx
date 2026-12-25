import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { useSession } from '../../api/session'
import { useAction } from '../../api/useAction'
import { useCan } from '../../api/useCan'
import { useResource } from '../../api/useResource'
import { QuietButton } from '../../components/QuietButton'
import { ErrorLine, Field } from '../../components/Field'
import type { SalesOrder, SectionProps } from './types'

interface Team {
  users: { userId: string; email: string }[]
}

/** Who is responsible for the order. Anyone may take it; the backend says who may name others. */
export function AssigneeControl({ order, onChanged }: SectionProps) {
  const { me } = useSession()
  const { busy, error, run } = useAction()
  const [choosing, setChoosing] = useState(false)
  const canChoose = useCan(order.allowedActions, 'assign-others')

  async function assign(userId: string | null) {
    const changed = await run(() =>
      api.put<SalesOrder>(`/v1/orders/${order.salesOrderId}/assignee`, { userId }),
    )
    if (changed) {
      setChoosing(false)
      onChanged(changed)
    }
  }

  return (
    <>
      <Stack direction="row" spacing={2} useFlexGap sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
        <Typography
          data-testid="order-assignee"
          sx={{ fontWeight: 'inherit', overflowWrap: 'anywhere' }}
        >
          {order.assignee?.email ?? 'Nobody yet'}
        </Typography>
        {me && order.assignee?.userId !== me.userId && (
          <Button size="small" disabled={busy} onClick={() => void assign(me.userId)}>
            Take it
          </Button>
        )}
        {canChoose && !choosing && (
          <Button size="small" disabled={busy} onClick={() => setChoosing(true)}>
            Choose someone
          </Button>
        )}
        {order.assignee && (
          <QuietButton disabled={busy} onClick={() => void assign(null)}>
            Clear
          </QuietButton>
        )}
        {choosing && <PersonSelect disabled={busy} onChosen={(id) => void assign(id)} />}
      </Stack>
      <ErrorLine message={error} />
    </>
  )
}

function PersonSelect(props: { disabled: boolean; onChosen: (userId: string) => void }) {
  const { data } = useResource(() => api.get<Team>('/v1/users'), [])
  return (
    <Field
      select
      label="Person responsible"
      testId="order-assignee-choice"
      sx={{ maxWidth: 320 }}
      disabled={props.disabled || !data}
      value=""
      onChange={(e) => props.onChosen(e.target.value)}
    >
      <option value="">Choose a person</option>
      {data?.users.map((u) => (
        <option key={u.userId} value={u.userId}>
          {u.email}
        </option>
      ))}
    </Field>
  )
}
