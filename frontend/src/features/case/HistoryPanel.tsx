import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import Typography from '@mui/material/Typography'
import type { TimelineItem } from '../../api/types'
import { summaryLabel } from './labels'

/** What happened to the case, oldest first, as the backend recorded it. */
export function HistoryPanel({ events }: { events: TimelineItem[] }) {
  return (
    <section aria-labelledby="history-heading" data-testid="history-panel">
      <Typography id="history-heading" variant="h6" component="h2">
        History
      </Typography>
      {events.length === 0 ? (
        <Typography>Nothing has happened on this case yet.</Typography>
      ) : (
        <List dense>
          {events.map((e) => (
            <ListItem key={e.eventId} data-testid="history-event">
              <ListItemText
                primary={e.summary ? summaryLabel(e.summary) : e.kind.replace(/-/g, ' ')}
                secondary={`${e.kind.replace(/-/g, ' ')} · ${new Date(e.time).toLocaleString()}`}
              />
            </ListItem>
          ))}
        </List>
      )}
    </section>
  )
}
