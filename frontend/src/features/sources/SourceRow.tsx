import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorLine } from '../../components/Field'
import { Icon } from '../../components/Icon'
import { QuietButton } from '../../components/QuietButton'
import { KINDS } from './types'
import type { Source, SourceKind, Sources } from './types'

const OUTCOMES: Record<Source['lastOutcome'], string> = {
  imported: 'New rows brought in',
  unchanged: 'Read, nothing had changed',
  failed: 'Could not be read',
}

interface Props {
  source: Source
  mayRemove: boolean
  onChanged: (sources: Sources) => void
}

/** One linked sheet: what it fills, how the last reading went, and reading it again. */
export function SourceRow({ source: s, mayRemove, onChanged }: Props) {
  const { busy, error, run } = useAction()
  const [removing, setRemoving] = useState(false)
  const { label, to } = KINDS[s.kind as SourceKind]
  const failed = s.lastOutcome === 'failed'

  async function read() {
    const next = await run(() => api.post<Sources>(`/v1/sources/${s.sourceId}/read`))
    if (next) onChanged(next)
  }

  return (
    <Box
      component="li"
      data-testid="source"
      sx={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 3,
        py: 4,
        borderTop: 1,
        borderColor: 'divider',
        overflowWrap: 'anywhere',
      }}
    >
      <Icon
        name="link"
        sx={{
          display: { xs: 'none', sm: 'block' },
          color: 'text.secondary',
          alignSelf: 'flex-start',
          mt: 0.5,
        }}
      />
      <Box sx={{ flex: '1 1 320px', minWidth: 0 }}>
        <Typography component="h3" sx={{ fontWeight: 600 }}>
          {s.name}
        </Typography>
        <Typography variant="body2" color="textSecondary">
          <Link to={to}>{label}</Link> from {s.host}
        </Typography>
        <Typography variant="body2" role="status" color={failed ? 'error' : 'textSecondary'}>
          {OUTCOMES[s.lastOutcome]}, {new Date(s.lastReadAt).toLocaleString()}.
          {s.lastDetail && ` ${s.lastDetail} The rows from before still count.`}
        </Typography>
      </Box>
      <Button
        size="small"
        variant="outlined"
        disabled={busy}
        aria-label={`Refresh ${s.name}`}
        data-testid="source-read"
        onClick={() => void read()}
      >
        {busy ? 'Reading…' : 'Refresh'}
      </Button>
      {mayRemove && (
        <QuietButton aria-label={`Remove ${s.name}`} onClick={() => setRemoving(true)}>
          Remove
        </QuietButton>
      )}
      <ErrorLine message={error} />
      <ConfirmDialog
        open={removing}
        title="Remove this link?"
        effect={`DueFlow forgets the link to ${s.name}. The rows already brought in stay.`}
        confirmLabel="Remove link"
        onConfirm={async () => onChanged(await api.del<Sources>(`/v1/sources/${s.sourceId}`))}
        onClose={() => setRemoving(false)}
      />
    </Box>
  )
}
