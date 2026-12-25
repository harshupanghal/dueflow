import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { QuietButton } from '../../components/QuietButton'
import { ErrorLine, Field } from '../../components/Field'
import { Icon } from '../../components/Icon'
import type { Dispatch, SalesOrder } from './types'

interface Props {
  dispatch: Dispatch
  path: string
  onChanged: (order: SalesOrder) => void
  onRemove: () => void
}

/** One dispatch. It is called delivered only once a person records the date it arrived. */
export function DispatchRow({ dispatch: d, path, onChanged, onRemove }: Props) {
  const { busy, error, run } = useAction()
  const [editing, setEditing] = useState(false)
  const [deliveredOn, setDeliveredOn] = useState('')
  const [reference, setReference] = useState('')

  async function save(body: { deliveredOn: string | null; reference: string | null }) {
    const changed = await run(() => api.put<SalesOrder>(`${path}/${d.dispatchId}/delivery`, body))
    if (changed) {
      setEditing(false)
      onChanged(changed)
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    void save({ deliveredOn, reference: reference.trim() || null })
  }

  return (
    <Box
      component="li"
      data-testid="dispatch-row"
      sx={{ py: 3.5, borderTop: 1, borderColor: 'divider' }}
    >
      <Typography sx={{ fontWeight: 500 }}>
        Sent {d.dispatchedOn}
        {d.reference && ` (${d.reference})`}:{' '}
        {d.lines.map((l) => `${l.item} ${l.quantity}`).join(', ')}
      </Typography>
      <Stack direction="row" spacing={2} useFlexGap sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
        <Icon
          name={d.deliveredOn ? 'success' : 'neutral'}
          weight={d.deliveredOn ? 'fill' : 'bold'}
          sx={{ fontSize: 18, color: d.deliveredOn ? 'success.main' : 'text.secondary' }}
        />
        <Typography variant="body2" color="textSecondary">
          {d.deliveredOn
            ? `Delivered ${d.deliveredOn}${d.proofReference ? `, proof ${d.proofReference}` : ', no proof number recorded'}`
            : 'Delivery not recorded'}
        </Typography>
        {d.deliveredOn ? (
          <QuietButton
            disabled={busy}
            onClick={() => void save({ deliveredOn: null, reference: null })}
          >
            Undo delivery
          </QuietButton>
        ) : (
          !editing && (
            <Button size="small" onClick={() => setEditing(true)}>
              Record delivery
            </Button>
          )
        )}
        <QuietButton aria-label={`Remove the dispatch of ${d.dispatchedOn}`} onClick={onRemove}>
          Remove
        </QuietButton>
      </Stack>
      {editing && !d.deliveredOn && (
        <form aria-label="Record delivery" onSubmit={submit}>
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={2}
            sx={{ alignItems: { xs: 'stretch', sm: 'flex-end' }, maxWidth: 760, my: 3 }}
          >
            <Field
              id={`${d.dispatchId}-date`}
              label="Delivered on"
              type="date"
              testId="delivery-date"
              required
              value={deliveredOn}
              onChange={(e) => setDeliveredOn(e.target.value)}
            />
            <Field
              id={`${d.dispatchId}-proof`}
              label="Proof of delivery number (optional)"
              testId="delivery-proof"
              value={reference}
              onChange={(e) => setReference(e.target.value)}
            />
            <Button
              type="submit"
              variant="contained"
              size="small"
              sx={{ flexShrink: 0 }}
              disabled={busy || !deliveredOn}
              data-testid="delivery-save"
            >
              Save delivery
            </Button>
            <Button size="small" disabled={busy} onClick={() => setEditing(false)}>
              Cancel
            </Button>
          </Stack>
        </form>
      )}
      <ErrorLine message={error} />
    </Box>
  )
}
