import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { TimelineItem } from '../../api/types'
import { readOnlyByScreenReader } from '../../theme/tokens'
import { EmptyState } from '../../components/EmptyState'
import { summaryLabel } from './labels'

/** What happened to the case, oldest first, as the backend recorded it. */
export function HistoryPanel({ events }: { events: TimelineItem[] }) {
  return (
    <section aria-labelledby="history-heading" data-testid="history-panel">
      <Typography id="history-heading" variant="h6" component="h2" sx={readOnlyByScreenReader}>
        History
      </Typography>
      {events.length === 0 ? (
        <EmptyState icon="audit" title="Nothing has happened on this case yet." />
      ) : (
        <Box component="ol" sx={{ listStyle: 'none', p: 0, m: 0, maxWidth: 720 }}>
          {events.map((e, index) => (
            <Box
              component="li"
              key={e.eventId}
              data-testid="history-event"
              sx={{ display: 'flex', gap: 4 }}
            >
              <Box
                aria-hidden="true"
                sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}
              >
                <Box
                  sx={{
                    width: 12,
                    height: 12,
                    mt: 1.5,
                    flexShrink: 0,
                    borderRadius: '50%',
                    bgcolor: 'primary.main',
                  }}
                />
                {index < events.length - 1 && (
                  <Box sx={{ width: 2, flexGrow: 1, bgcolor: 'divider' }} />
                )}
              </Box>
              <Box sx={{ pb: 5 }}>
                <Typography variant="subtitle2">
                  {e.summary ? summaryLabel(e.summary) : e.kind.replace(/-/g, ' ')}
                </Typography>
                <Typography variant="body2" color="textSecondary">
                  {`${e.kind.replace(/-/g, ' ')} · ${new Date(e.time).toLocaleString()}`}
                </Typography>
              </Box>
            </Box>
          ))}
        </Box>
      )}
    </section>
  )
}
