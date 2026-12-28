import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { count } from '../../components/count'
import { OrderDraftRow } from './OrderDraftRow'
import { canAdd } from './useOrderDrafts'
import type { useOrderDrafts } from './useOrderDrafts'

interface Props {
  drafts: ReturnType<typeof useOrderDrafts>
  onClose: () => void
}

/** The orders that were read: only the chosen ones are added. */
export function OrderDrafts({ drafts, onClose }: Props) {
  const { buyers, choices, busy, change, add } = drafts
  const chosen = (choices ?? []).filter((c) => c.chosen && canAdd(c)).length
  return (
    <>
      {choices && (
        <section aria-labelledby="tally-title">
          <Typography id="tally-title" variant="subtitle1" component="h3" sx={{ mb: 2 }}>
            {count(choices.length, 'sales order')} found
          </Typography>
          <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
            {choices.map((choice, at) => (
              <OrderDraftRow
                key={at}
                choice={choice}
                buyers={buyers}
                busy={busy}
                onChange={(over) => change(at, over)}
              />
            ))}
          </Box>
        </section>
      )}
      <Stack direction="row" spacing={2}>
        <Button
          variant="contained"
          size="small"
          disabled={busy || chosen === 0}
          data-testid="tally-add"
          onClick={() => void add()}
        >
          {busy && choices ? 'Adding…' : chosen ? `Add ${count(chosen, 'order')}` : 'Add orders'}
        </Button>
        <Button size="small" disabled={busy} onClick={onClose}>
          Close
        </Button>
      </Stack>
    </>
  )
}
