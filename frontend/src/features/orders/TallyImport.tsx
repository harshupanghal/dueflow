import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { api } from '../../api/client'
import { ErrorLine, Field } from '../../components/Field'
import { OrderDrafts } from './OrderDrafts'
import { TallySentOrders } from './TallySentOrders'
import type { TallyDraft } from './types'
import { useOrderDrafts } from './useOrderDrafts'

interface Props {
  onAdded: () => void
  onClose: () => void
}

/** Sales orders from a Tally export: shown first, and only the chosen ones are added. */
export function TallyImport({ onAdded, onClose }: Props) {
  const drafts = useOrderDrafts(onAdded)
  const { choices, busy, error, read, forget } = drafts

  function open(file: File | undefined) {
    if (!file) return forget()
    const form = new FormData()
    form.set('file', file)
    void read(() => api.upload<TallyDraft>('/v1/orders/tally-drafts', form))
  }

  return (
    <Stack spacing={4}>
      <TallySentOrders busy={busy} onRead={(drafts) => void read(drafts)} />
      <Field
        label="Sales orders from Tally (XML)"
        type="file"
        testId="tally-file"
        disabled={busy}
        slotProps={{ htmlInput: { 'data-testid': 'tally-file', accept: '.xml' } }}
        helperText="In Tally, open the sales orders, choose Export, and pick the format XML (Data Interchange)."
        onChange={(e) => open((e.target as HTMLInputElement).files?.[0])}
      />
      <ErrorLine message={error} />
      {busy && !choices && (
        <Typography variant="body2" role="status">
          Reading the orders…
        </Typography>
      )}
      <OrderDrafts drafts={drafts} onClose={onClose} />
    </Stack>
  )
}
