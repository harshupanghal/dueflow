import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { count } from '../../components/count'
import { ErrorLine, Field } from '../../components/Field'
import { TallyOrderRow } from './TallyOrderRow'
import { canAdd, useTallyImport } from './useTallyImport'

interface Props {
  onAdded: () => void
  onClose: () => void
}

/** Sales orders from a Tally export: shown first, and only the chosen ones are added. */
export function TallyImport({ onAdded, onClose }: Props) {
  const { buyers, choices, busy, error, read, change, add } = useTallyImport(onAdded)
  const chosen = (choices ?? []).filter((c) => c.chosen && canAdd(c)).length
  return (
    <Stack spacing={4}>
      <Field
        label="Sales orders from Tally (XML)"
        type="file"
        testId="tally-file"
        disabled={busy}
        slotProps={{ htmlInput: { 'data-testid': 'tally-file', accept: '.xml' } }}
        helperText="In Tally, open the sales orders, choose Export, and pick the format XML (Data Interchange)."
        onChange={(e) => void read((e.target as HTMLInputElement).files?.[0] ?? null)}
      />
      <ErrorLine message={error} />
      {busy && !choices && (
        <Typography variant="body2" role="status">
          Reading the orders…
        </Typography>
      )}
      {choices && (
        <section aria-labelledby="tally-title">
          <Typography id="tally-title" variant="subtitle1" component="h3" sx={{ mb: 2 }}>
            {count(choices.length, 'sales order')} found
          </Typography>
          <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
            {choices.map((choice, at) => (
              <TallyOrderRow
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
    </Stack>
  )
}
